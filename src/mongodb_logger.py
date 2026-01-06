from pymongo import MongoClient
from datetime import datetime
from config import config
import json

class MongoDBLogger:
    def __init__(self):
        self.client = MongoClient(config.MONGODB_URI)
        self.db = self.client[config.MONGODB_DB]
        self.collection = self.db['change_logs']
        self.stats_collection = self.db['statistics']
        
    def log_change(self, operation, table, record_id, old_data, new_data, changed_at):
        """
        Log a change to MongoDB
        
        Args:
            operation: INSERT, UPDATE, or DELETE
            table: Table name (customers or orders)
            record_id: ID of the changed record
            old_data: Old data as JSON string
            new_data: New data as JSON string
            changed_at: Timestamp of change
        """
        try:
            # Parse JSON strings to dictionaries
            old_dict = json.loads(old_data) if old_data else None
            new_dict = json.loads(new_data) if new_data else None
            
            # Prepare document for MongoDB
            document = {
                "operation": operation,
                "table": table,
                "record_id": record_id,
                "old_data": old_dict,
                "new_data": new_dict,
                "changed_at": changed_at,
                "logged_to_mongodb_at": datetime.utcnow()
            }
            
            # Add specific fields based on table for easier querying
            if table == "orders" and new_dict:
                document.update({
                    "order_id": new_dict.get("order_id"),
                    "customer_id": new_dict.get("customer_id"),
                    "product": new_dict.get("product"),
                    "amount": new_dict.get("amount"),
                    "status": new_dict.get("status")
                })
            elif table == "customers" and new_dict:
                document.update({
                    "customer_id": new_dict.get("customer_id"),
                    "name": new_dict.get("name"),
                    "email": new_dict.get("email")
                })
            
            # Insert to MongoDB
            result = self.collection.insert_one(document)
            
            # Update statistics
            self._update_statistics(operation, table)
            
            return result.inserted_id
            
        except Exception as e:
            print(f" Error logging to MongoDB: {e}")
            return None
    
    def _update_statistics(self, operation, table):
        """Update statistics collection"""
        try:
            # Increment counters
            self.stats_collection.update_one(
                {"_id": "totals"},
                {
                    "$inc": {
                        f"total_{operation.lower()}": 1,
                        f"{table}_{operation.lower()}": 1,
                        "total_changes": 1
                    },
                    "$set": {
                        "last_updated": datetime.utcnow()
                    }
                },
                upsert=True
            )
        except Exception as e:
            print(f"  Warning: Could not update statistics: {e}")
    
    def get_statistics(self):
        """Get current statistics"""
        return self.stats_collection.find_one({"_id": "totals"})
    
    def close(self):
        """Close MongoDB connection"""
        self.client.close()