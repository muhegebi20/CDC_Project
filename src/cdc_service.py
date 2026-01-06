from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from config import config
from models import OrdersLog, CustomersLog
from mongodb_logger import MongoDBLogger
import time
import signal
import sys

class CDCService:
    def __init__(self):
        # PostgreSQL connection
        self.engine = create_engine(config.POSTGRES_URI)
        Session = sessionmaker(bind=self.engine)
        self.session = Session()
        
        # MongoDB logger
        self.mongo_logger = MongoDBLogger()
        
        # Service state
        self.running = False
        self.total_processed = 0
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, sig, frame):
        """Handle shutdown signals gracefully"""
        print("\n\n  Shutdown signal received. Stopping CDC service...")
        self.running = False
    
    def process_orders_log(self):
        """Process unprocessed orders_log entries"""
        try:
            # Get unprocessed logs
            logs = self.session.query(OrdersLog).filter(
                OrdersLog.processed == 0
            ).order_by(OrdersLog.log_id).all()
            
            processed_count = 0
            for log in logs:
                # Log to MongoDB
                mongo_id = self.mongo_logger.log_change(
                    operation=log.operation,
                    table=log.table_name,
                    record_id=log.record_id,
                    old_data=log.old_data,
                    new_data=log.new_data,
                    changed_at=log.changed_at
                )
                
                if mongo_id:
                    # Mark as processed
                    log.processed = 1
                    processed_count += 1
                    
                    print(f" Processed Orders Log #{log.log_id}: {log.operation} on record {log.record_id}")
            
            # Commit changes
            if processed_count > 0:
                self.session.commit()
                self.total_processed += processed_count
            
            return processed_count
            
        except Exception as e:
            print(f" Error processing orders log: {e}")
            self.session.rollback()
            return 0
    
    def process_customers_log(self):
        """Process unprocessed customers_log entries"""
        try:
            # Get unprocessed logs
            logs = self.session.query(CustomersLog).filter(
                CustomersLog.processed == 0
            ).order_by(CustomersLog.log_id).all()
            
            processed_count = 0
            for log in logs:
                # Log to MongoDB
                mongo_id = self.mongo_logger.log_change(
                    operation=log.operation,
                    table=log.table_name,
                    record_id=log.record_id,
                    old_data=log.old_data,
                    new_data=log.new_data,
                    changed_at=log.changed_at
                )
                
                if mongo_id:
                    # Mark as processed
                    log.processed = 1
                    processed_count += 1
                    
                    print(f" Processed Customers Log #{log.log_id}: {log.operation} on record {log.record_id}")
            
            # Commit changes
            if processed_count > 0:
                self.session.commit()
                self.total_processed += processed_count
            
            return processed_count
            
        except Exception as e:
            print(f" Error processing customers log: {e}")
            self.session.rollback()
            return 0
    
    def poll_once(self):
        """Poll both log tables once"""
        orders_processed = self.process_orders_log()
        customers_processed = self.process_customers_log()
        
        total = orders_processed + customers_processed
        
        if total > 0:
            print(f" Processed {total} log entries (Orders: {orders_processed}, Customers: {customers_processed})")
        
        return total
    
    def start(self):
        """Start the CDC service with continuous polling"""
        print("=" * 70)
        print(" CDC SERVICE STARTED")
        print("=" * 70)
        print(f" PostgreSQL: {config.POSTGRES_DB}")
        print(f" MongoDB: {config.MONGODB_DB}")
        print(f"⏱  Polling interval: {config.POLLING_INTERVAL} seconds")
        print("=" * 70)
        print("\n Press Ctrl+C to stop the service\n")
        
        self.running = True
        
        try:
            while self.running:
                # Poll for changes
                processed = self.poll_once()
                
                if processed == 0:
                    print(f" No new changes. Waiting {config.POLLING_INTERVAL} seconds...")
                
                # statistics
                stats = self.mongo_logger.get_statistics()
                if stats:
                    print(f" Total changes logged: {stats.get('total_changes', 0)}")
                
                # Wait before next poll
                time.sleep(config.POLLING_INTERVAL)
                
        except KeyboardInterrupt:
            print("\n  Keyboard interrupt received")
        finally:
            self._shutdown()
    
    def _shutdown(self):
        """Clean shutdown"""
        print("\n" + "=" * 70)
        print(" SHUTTING DOWN CDC SERVICE")
        print("=" * 70)
        print(f" Total entries processed in this session: {self.total_processed}")
        
        # final statistics
        stats = self.mongo_logger.get_statistics()
        if stats:
            print("\n Final Statistics:")
            print(f"Total changes: {stats.get('total_changes', 0)}")
            print(f"INSERT operations: {stats.get('total_insert', 0)}")
            print(f"UPDATE operations: {stats.get('total_update', 0)}")
            print(f"DELETE operations: {stats.get('total_delete', 0)}")
        
        # Close connections
        self.session.close()
        self.mongo_logger.close()
        
        print("\n CDC Service stopped gracefully")
        print("=" * 70)

def main():
    cdc = CDCService()
    cdc.start()

if __name__ == "__main__":
    main()