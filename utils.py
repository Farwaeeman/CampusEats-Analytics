import pandas as pd
import os
from datetime import datetime

def load_all_data():
    data_path = "campuseats_data"
    
    stalls = pd.read_csv(os.path.join(data_path, "stalls.csv"))
    students = pd.read_csv(os.path.join(data_path, "students.csv"))
    orders = pd.read_csv(os.path.join(data_path, "orders.csv"))
    order_items = pd.read_csv(os.path.join(data_path, "order_items.csv"))
    weather = pd.read_csv(os.path.join(data_path, "weather.csv"))
    
    # Important cleaning and feature creation
    orders['order_timestamp'] = pd.to_datetime(orders['order_timestamp'], errors='coerce')
    orders['date'] = orders['order_timestamp'].dt.date
    orders['hour'] = orders['order_timestamp'].dt.hour
    orders['day_of_week'] = orders['order_timestamp'].dt.day_name()
    orders['month'] = orders['order_timestamp'].dt.month
    orders['is_exam_season'] = orders['month'].apply(lambda x: 1 if x in [5, 6, 11, 12] else 0)
    
    print("✅ All data loaded and prepared successfully!")
    print(f"Total Orders: {len(orders):,}")
    print(f"Date range: {orders['date'].min()} to {orders['date'].max()}")
    
    return stalls, students, orders, order_items, weather

# Test when running directly
if __name__ == "__main__":
    stalls, students, orders, order_items, weather = load_all_data()
    print("\nColumns in Orders:", orders.columns.tolist())
