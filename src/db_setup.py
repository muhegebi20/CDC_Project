from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from pymongo import MongoClient
from config import config
from models import Base, Customer, Order, OrdersLog, CustomersLog
import sys

def create_postgres_tables():
    """Create all tables in PostgreSQL"""
    print(" Creating PostgreSQL tables...")
    
    try:
        engine = create_engine(config.POSTGRES_URI, echo=True)
        
        # Create all tables
        Base.metadata.create_all(engine)
        
        print(" PostgreSQL tables created successfully!")
        return engine
        
    except Exception as e:
        print(f" Error creating PostgreSQL tables: {e}")
        sys.exit(1)

def create_triggers(engine):
    """Create triggers for CDC on Orders and Customers tables"""
    print("\n Creating triggers...")
    
    # Trigger for Orders table
    orders_trigger_sql = """
    -- Drop existing triggers if they exist
    DROP TRIGGER IF EXISTS orders_insert_trigger ON orders;
    DROP TRIGGER IF EXISTS orders_update_trigger ON orders;
    DROP TRIGGER IF EXISTS orders_delete_trigger ON orders;
    DROP FUNCTION IF EXISTS log_orders_changes();
    
    -- Create function to log changes
    CREATE OR REPLACE FUNCTION log_orders_changes()
    RETURNS TRIGGER AS $$
    BEGIN
        IF (TG_OP = 'INSERT') THEN
            INSERT INTO orders_log (operation, table_name, record_id, old_data, new_data, changed_at, processed)
            VALUES ('INSERT', 'orders', NEW.order_id, NULL, 
                    json_build_object(
                        'order_id', NEW.order_id,
                        'customer_id', NEW.customer_id,
                        'product', NEW.product,
                        'amount', NEW.amount,
                        'status', NEW.status
                    )::text,
                    NOW(), 0);
            RETURN NEW;
            
        ELSIF (TG_OP = 'UPDATE') THEN
            INSERT INTO orders_log (operation, table_name, record_id, old_data, new_data, changed_at, processed)
            VALUES ('UPDATE', 'orders', NEW.order_id,
                    json_build_object(
                        'order_id', OLD.order_id,
                        'customer_id', OLD.customer_id,
                        'product', OLD.product,
                        'amount', OLD.amount,
                        'status', OLD.status
                    )::text,
                    json_build_object(
                        'order_id', NEW.order_id,
                        'customer_id', NEW.customer_id,
                        'product', NEW.product,
                        'amount', NEW.amount,
                        'status', NEW.status
                    )::text,
                    NOW(), 0);
            RETURN NEW;
            
        ELSIF (TG_OP = 'DELETE') THEN
            INSERT INTO orders_log (operation, table_name, record_id, old_data, new_data, changed_at, processed)
            VALUES ('DELETE', 'orders', OLD.order_id,
                    json_build_object(
                        'order_id', OLD.order_id,
                        'customer_id', OLD.customer_id,
                        'product', OLD.product,
                        'amount', OLD.amount,
                        'status', OLD.status
                    )::text,
                    NULL, NOW(), 0);
            RETURN OLD;
        END IF;
    END;
    $$ LANGUAGE plpgsql;
    
    -- Create triggers
    CREATE TRIGGER orders_insert_trigger
        AFTER INSERT ON orders
        FOR EACH ROW
        EXECUTE FUNCTION log_orders_changes();
    
    CREATE TRIGGER orders_update_trigger
        AFTER UPDATE ON orders
        FOR EACH ROW
        EXECUTE FUNCTION log_orders_changes();
    
    CREATE TRIGGER orders_delete_trigger
        AFTER DELETE ON orders
        FOR EACH ROW
        EXECUTE FUNCTION log_orders_changes();
    """
    
    # Trigger for Customers table
    customers_trigger_sql = """
    -- Drop existing triggers if they exist
    DROP TRIGGER IF EXISTS customers_insert_trigger ON customers;
    DROP TRIGGER IF EXISTS customers_update_trigger ON customers;
    DROP TRIGGER IF EXISTS customers_delete_trigger ON customers;
    DROP FUNCTION IF EXISTS log_customers_changes();
    
    -- Create function to log changes
    CREATE OR REPLACE FUNCTION log_customers_changes()
    RETURNS TRIGGER AS $$
    BEGIN
        IF (TG_OP = 'INSERT') THEN
            INSERT INTO customers_log (operation, table_name, record_id, old_data, new_data, changed_at, processed)
            VALUES ('INSERT', 'customers', NEW.customer_id, NULL,
                    json_build_object(
                        'customer_id', NEW.customer_id,
                        'name', NEW.name,
                        'email', NEW.email
                    )::text,
                    NOW(), 0);
            RETURN NEW;
            
        ELSIF (TG_OP = 'UPDATE') THEN
            INSERT INTO customers_log (operation, table_name, record_id, old_data, new_data, changed_at, processed)
            VALUES ('UPDATE', 'customers', NEW.customer_id,
                    json_build_object(
                        'customer_id', OLD.customer_id,
                        'name', OLD.name,
                        'email', OLD.email
                    )::text,
                    json_build_object(
                        'customer_id', NEW.customer_id,
                        'name', NEW.name,
                        'email', NEW.email
                    )::text,
                    NOW(), 0);
            RETURN NEW;
            
        ELSIF (TG_OP = 'DELETE') THEN
            INSERT INTO customers_log (operation, table_name, record_id, old_data, new_data, changed_at, processed)
            VALUES ('DELETE', 'customers', OLD.customer_id,
                    json_build_object(
                        'customer_id', OLD.customer_id,
                        'name', OLD.name,
                        'email', OLD.email
                    )::text,
                    NULL, NOW(), 0);
            RETURN OLD;
        END IF;
    END;
    $$ LANGUAGE plpgsql;
    
    -- Create triggers
    CREATE TRIGGER customers_insert_trigger
        AFTER INSERT ON customers
        FOR EACH ROW
        EXECUTE FUNCTION log_customers_changes();
    
    CREATE TRIGGER customers_update_trigger
        AFTER UPDATE ON customers
        FOR EACH ROW
        EXECUTE FUNCTION log_customers_changes();
    
    CREATE TRIGGER customers_delete_trigger
        AFTER DELETE ON customers
        FOR EACH ROW
        EXECUTE FUNCTION log_customers_changes();
    """
    
    try:
        with engine.connect() as conn:
            # Execute orders triggers
            conn.execute(text(orders_trigger_sql))
            conn.commit()
            print(" Orders table triggers created!")
            
            # Execute customers triggers
            conn.execute(text(customers_trigger_sql))
            conn.commit()
            print(" Customers table triggers created!")
            
    except Exception as e:
        print(f" Error creating triggers: {e}")
        sys.exit(1)

def setup_mongodb():
    """Setup MongoDB collections and indexes"""
    print("\n Setting up MongoDB...")
    
    try:
        client = MongoClient(config.MONGODB_URI)
        db = client[config.MONGODB_DB]
        
        # Create collections
        collections = ['change_logs', 'statistics']
        
        for collection in collections:
            if collection not in db.list_collection_names():
                db.create_collection(collection)
                print(f" Collection '{collection}' created!")
            else:
                print(f"ℹ  Collection '{collection}' already exists")
        
        # Create indexes for better query performance
        db.change_logs.create_index([("changed_at", -1)])  # For time-based queries
        db.change_logs.create_index([("table", 1)])  # For table-specific queries
        db.change_logs.create_index([("operation", 1)])  # For operation-specific queries
        
        print(" MongoDB indexes created!")
        
        client.close()
        
    except Exception as e:
        print(f" Error setting up MongoDB: {e}")
        sys.exit(1)

def insert_sample_data(engine):
    """Insert some sample data for testing"""
    print("\n Inserting sample data...")
    
    try:
        Session = sessionmaker(bind=engine)
        session = Session()
        
        # Add sample customers
        customers = [
            Customer(customer_id=1, name="Ahmet Yılmaz", email="ahmet@example.com"),
            Customer(customer_id=2, name="Ayşe Demir", email="ayse@example.com"),
            Customer(customer_id=3, name="Mehmet Kaya", email="mehmet@example.com"),
        ]
        
        session.add_all(customers)
        session.commit()
        print(" Sample customers inserted!")
        
        # Add sample orders
        orders = [
            Order(order_id=101, customer_id=1, product="Laptop", amount=1200.50, status="Pending"),
            Order(order_id=102, customer_id=2, product="Mouse", amount=25.99, status="Shipped"),
            Order(order_id=103, customer_id=1, product="Keyboard", amount=75.00, status="Delivered"),
        ]
        
        session.add_all(orders)
        session.commit()
        print(" Sample orders inserted!")
        
        session.close()
        
    except Exception as e:
        print(f" Error inserting sample data: {e}")
        sys.exit(1)

def main():
    """Main setup function"""
    print("=" * 60)
    print(" CDC PROJECT - DATABASE SETUP")
    print("=" * 60)
    
    # Step 1: Create PostgreSQL tables
    engine = create_postgres_tables()
    
    # Step 2: Create triggers
    create_triggers(engine)
    
    # Step 3: Setup MongoDB
    setup_mongodb()
    
    # Step 4: Insert sample data
    insert_sample_data(engine)
    
    print("\n" + "=" * 60)
    print(" DATABASE SETUP COMPLETED SUCCESSFULLY!")
    print("=" * 60)

if __name__ == "__main__":
    main()