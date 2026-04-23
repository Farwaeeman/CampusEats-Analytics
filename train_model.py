import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import LabelEncoder
import joblib
import os

print("🔄 Loading data for model training...")

# Load the necessary files
orders = pd.read_csv('campuseats_data/orders.csv')
# Try to parse dates safely
if 'order_timestamp' in orders.columns:
    orders['order_timestamp'] = pd.to_datetime(orders['order_timestamp'], errors='coerce')

# Basic feature engineering on orders
orders['hour_of_day'] = orders['order_timestamp'].dt.hour
orders['day_of_week'] = orders['order_timestamp'].dt.day_name()
orders['month'] = orders['order_timestamp'].dt.month
orders['is_exam_season'] = orders['month'].apply(lambda x: 1 if x in [5, 6, 11, 12] else 0)

print(f"✅ Loaded {len(orders):,} orders")

# === Create Student Features ===
student_features = orders.groupby('student_id').agg({
    'total_order_value': ['mean', 'std', 'count'],
    'rating': 'mean'
}).reset_index()

student_features.columns = ['student_id', 'past_avg_spend', 'spend_std', 'order_frequency', 'avg_rating']
student_features['spend_std'] = student_features['spend_std'].fillna(0)

print("✅ Student features created")

# === Get Favorite Category per Student ===
# Merge with order_items to get category
if 'order_items.csv' in os.listdir('campuseats_data'):
    order_items = pd.read_csv('campuseats_data/order_items.csv')
    # Assuming order_items has 'order_id' and 'category' or 'item_name'
    # Adjust based on your actual columns
    if 'category' in order_items.columns:
        cat_col = 'category'
    elif 'item_name' in order_items.columns:
        # If only item_name, we'll use it as proxy for now
        cat_col = 'item_name'
    else:
        cat_col = None
    
    if cat_col:
        merged_items = orders[['order_id', 'student_id']].merge(order_items, on='order_id', how='left')
        fav_category = merged_items.groupby(['student_id', cat_col]).size().reset_index(name='count')
        fav_category = fav_category.sort_values('count', ascending=False).groupby('student_id').first().reset_index()
        fav_category = fav_category[['student_id', cat_col]].rename(columns={cat_col: 'favorite_category'})
        
        student_features = student_features.merge(fav_category, on='student_id', how='left')
    else:
        student_features['favorite_category'] = 'Fast Food'  # fallback

student_features['favorite_category'] = student_features['favorite_category'].fillna('Unknown')

# === Prepare ML Dataset ===
ml_data = orders.merge(student_features, on='student_id', how='left')

# Encode categorical variables
le_day = LabelEncoder()
le_category = LabelEncoder()

ml_data['day_encoded'] = le_day.fit_transform(ml_data['day_of_week'])
ml_data['category_encoded'] = le_category.fit_transform(ml_data['favorite_category'])
ml_data['is_exam_encoded'] = ml_data['is_exam_season'].astype(int)

# Features for prediction
feature_cols = ['past_avg_spend', 'order_frequency', 'hour_of_day', 
                'spend_std', 'day_encoded', 'category_encoded', 'is_exam_encoded']

# Keep only complete rows
ml_data_clean = ml_data[feature_cols + ['total_order_value']].dropna()

X = ml_data_clean[feature_cols]
y = ml_data_clean['total_order_value']

print(f"✅ Training on {len(X):,} samples")

# Train Random Forest
model = RandomForestRegressor(n_estimators=100, max_depth=12, random_state=42, n_jobs=-1)
model.fit(X, y)

# Save everything
os.makedirs('models', exist_ok=True)
joblib.dump(model, 'models/order_prediction_model.pkl')
joblib.dump(le_day, 'models/day_encoder.pkl')
joblib.dump(le_category, 'models/category_encoder.pkl')
joblib.dump(student_features, 'models/student_features.pkl')

print("🎉 Model training completed successfully!")
print(f"   R² Score on training data: {model.score(X, y):.3f}")
print(f"   Model saved in 'models/' folder")
print(f"   You can now refresh the dashboard and use the Prediction Tool")

