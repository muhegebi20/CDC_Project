from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import declarative_base, relationship
from datetime import datetime

Base = declarative_base()

class Customer(Base):
    __tablename__ = 'customers'
    
    customer_id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    
    def __repr__(self):
        return f"<Customer(id={self.customer_id}, name='{self.name}', email='{self.email}')>"


class Order(Base):
    __tablename__ = 'orders'
    
    order_id = Column(Integer, primary_key=True)
    customer_id = Column(Integer, ForeignKey('customers.customer_id'), nullable=False)
    product = Column(String(100), nullable=False)
    amount = Column(Float, nullable=False)
    status = Column(String(50), nullable=False)

    def __repr__(self):
        return f"<Order(id={self.order_id}, customer_id={self.customer_id}, product='{self.product}', amount={self.amount}, status='{self.status}')>"


class OrdersLog(Base):
    __tablename__ = 'orders_log'
    
    log_id = Column(Integer, primary_key=True, autoincrement=True)
    operation = Column(String(10), nullable=False)  # INSERT, UPDATE, DELETE
    table_name = Column(String(50), nullable=False)
    record_id = Column(Integer, nullable=False)
    old_data = Column(String(1000))  # JSON string
    new_data = Column(String(1000))  # JSON string
    changed_at = Column(DateTime, default=datetime.utcnow)
    processed = Column(Integer, default=0)  # 0: işlenmedi, 1: işlendi
    
    def __repr__(self):
        return f"<OrdersLog(id={self.log_id}, operation='{self.operation}', record_id={self.record_id}, processed={self.processed})>"


class CustomersLog(Base):
    __tablename__ = 'customers_log'
    
    log_id = Column(Integer, primary_key=True, autoincrement=True)
    operation = Column(String(10), nullable=False)
    table_name = Column(String(50), nullable=False)
    record_id = Column(Integer, nullable=False)
    old_data = Column(String(1000))
    new_data = Column(String(1000))
    changed_at = Column(DateTime, default=datetime.utcnow)
    processed = Column(Integer, default=0)
    
    def __repr__(self):
        return f"<CustomersLog(id={self.log_id}, operation='{self.operation}', record_id={self.record_id}, processed={self.processed})>"