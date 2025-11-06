# codedoc/monitoring_service.py
import multiprocessing
from multiprocessing.synchronize import Lock
from typing import cast
import threading
import time
import os
import signal
from log import logger
from runner import Runner
from webhook_handler import WebhookHandler, PollerService

# --- Task Definition ---
# Using a simple string for tasks. In a more complex system, this could be a data class.
RUN_DOCS_TASK = "RUN_DOCUMENTATION_PIPELINE"

def worker_process(task_queue: multiprocessing.Queue, lock: Lock):
    """
    This function runs in a separate, dedicated process.
    It continuously listens for tasks on the queue and executes them.
    This is our "workhorse".
    """
    # Set a name for logging purposes
    process_name = multiprocessing.current_process().name
    logger.info(f"Worker process '{process_name}' started. Waiting for tasks.")

    # Graceful shutdown setup
    def shutdown_handler(signum, frame):
        logger.info(f"Worker process '{process_name}' received shutdown signal. Exiting.")
        exit(0)

    signal.signal(signal.SIGINT, shutdown_handler)
    signal.signal(signal.SIGTERM, shutdown_handler)

    while True:
        try:
            # Block and wait for a task to appear on the queue
            task = task_queue.get()
            
            if task is None:  # A 'None' task is our signal to shut down
                logger.info(f"Worker '{process_name}' received shutdown task. Exiting.")
                break

            if isinstance(task, dict) and task.get('type') == RUN_DOCS_TASK:
                logger.info(f"Worker '{process_name}' received task: {task.get('type')}")
                
                # Acquire the lock to ensure only one runner is active across all workers
                if lock.acquire():
                    logger.info("Worker lock acquired. Starting the LangGraph runner.")
                    try:
                        # Create a fresh runner instance for this job
                        runner_instance = Runner()
                        runner_instance.run()
                        logger.info("LangGraph runner finished successfully.")
                    except Exception as e:
                        logger.error(f"An error occurred in the LangGraph runner: {e}", exc_info=True)
                    finally:
                        lock.release()
                        logger.info("Worker lock released.")
                else:
                    logger.warning("Another documentation run is already in progress. Task skipped.")
            else:
                logger.warning(f"Worker '{process_name}' received unknown task: {task}")

        except (KeyboardInterrupt, SystemExit):
            break
        except Exception as e:
            logger.error(f"An unexpected error occurred in worker process '{process_name}': {e}", exc_info=True)
            # Sleep briefly to prevent rapid-fire error loops
            time.sleep(1)


class MonitoringService:
    """
    Manages the entire monitoring and documentation generation lifecycle.
    - Starts and stops a dedicated worker process.
    - Manages a shared task queue.
    - Runs the webhook and poller as triggers.
    """
    def __init__(self):
        # Using a multiprocessing Manager to create a shared lock and queue
        # that can be safely accessed by the main process and the worker process.
        self.manager = multiprocessing.Manager()
        self.task_queue = cast(multiprocessing.Queue, self.manager.Queue())
        self.lock = self.manager.Lock()
        
        self.worker_process = None
        self.webhook_handler = WebhookHandler(self.task_queue)
        self.poller = PollerService(self.task_queue)

        logger.info("Production-grade MonitoringService initialized.")

    def start(self):
        """Starts the worker process and all trigger services."""
        logger.info("Starting Monitoring Service...")

        # 1. Start the dedicated worker process
        self.worker_process = multiprocessing.Process(
            target=worker_process,
            args=(self.task_queue, self.lock),
            name="DocGen-Worker"
        )
        self.worker_process.start()
        logger.info(f"Worker process started with PID: {self.worker_process.pid}")

        # 2. Start the trigger services (webhook and poller)
        self.webhook_handler.start()
        self.poller.start()

        logger.info("Monitoring Service is now running.")
        # In a real daemon, this would just return. For interactive use,
        # we can wait for the user to press Ctrl+C.
        try:
            # Keep the main thread alive to manage child processes
            self.worker_process.join()
        except KeyboardInterrupt:
            logger.info("Shutdown signal received in main process.")
        finally:
            self.stop()

    def stop(self):
        """Gracefully shuts down all components of the service."""
        logger.info("Stopping Monitoring Service...")

        # 1. Stop the triggers
        self.webhook_handler.stop()
        self.poller.stop()

        # 2. Signal the worker process to shut down by sending the 'None' task
        if self.worker_process and self.worker_process.is_alive():
            logger.info("Sending shutdown signal to worker process...")
            self.task_queue.put(None)
            self.worker_process.join(timeout=10) # Wait up to 10s for clean exit

            # If it's still alive, terminate it
            if self.worker_process.is_alive():
                logger.warning("Worker process did not exit gracefully. Terminating.")
                self.worker_process.terminate()

        self.manager.shutdown()
        logger.info("Monitoring Service has been stopped.")

if __name__ == '__main__':
    # A quick test to ensure the worker process starts and can be shut down.
    service = MonitoringService()
    
    # In a real scenario, you'd call service.start()
    # For this test, we'll manually start, add a task, and stop.
    print("--- Starting Monitoring Service Test ---")
    
    # We can't use service.start() directly here because it blocks.
    # So we'll simulate the process manually.
    worker = multiprocessing.Process(target=worker_process, args=(service.task_queue, service.lock))
    worker.start()

    print("--- Sending a test task to the worker ---")
    service.task_queue.put(RUN_DOCS_TASK)
    time.sleep(2) # Give the worker time to process

    print("--- Sending shutdown signal to the worker ---")
    service.task_queue.put(None)
    worker.join(timeout=5)

    if worker.is_alive():
        print("!!! Worker did not shut down correctly. Terminating. !!!")
        worker.terminate()
    else:
        print("--- Worker shut down gracefully. ---")

    print("--- Monitoring Service Test Finished ---")
