"""
Bonus Advanced Features: Machine Learning & Optimization
This module demonstrates additional ML and optimization capabilities
that can be integrated into the SmartRoute platform.
"""

import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier, GradientBoostingRegressor
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import accuracy_score, mean_absolute_error
import warnings
warnings.filterwarnings('ignore')

# ============================================================================
# FEATURE 1: ML-Based Delay Prediction Model
# ============================================================================

def train_delay_prediction_model(df):
    """
    Train a Random Forest classifier to predict delivery delays
    Uses multiple features for better accuracy
    """
    print("🤖 Training ML Delay Prediction Model...")
    
    # Prepare features
    features = df[[
        'Distance_KM', 'Traffic_Delay_Minutes', 'Fuel_Consumption_L',
        'Order_Value_INR', 'Promised_Delivery_Days'
    ]].copy()
    
    # Encode categorical variables
    le_priority = LabelEncoder()
    le_carrier = LabelEncoder()
    le_weather = LabelEncoder()
    
    features['Priority_Encoded'] = le_priority.fit_transform(df['Priority'])
    features['Carrier_Encoded'] = le_carrier.fit_transform(df['Carrier'])
    features['Weather_Encoded'] = le_weather.fit_transform(df['Weather_Impact'].fillna('None'))
    
    # Target variable: Will it be delayed?
    target = (df['Delivery_Status'] != 'On-Time').astype(int)
    
    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        features, target, test_size=0.2, random_state=42
    )
    
    # Train Random Forest
    model = RandomForestClassifier(
        n_estimators=100,
        max_depth=10,
        random_state=42,
        class_weight='balanced'
    )
    model.fit(X_train, y_train)
    
    # Evaluate
    y_pred = model.predict(X_test)
    accuracy = accuracy_score(y_test, y_pred)
    
    print(f"✅ Model Accuracy: {accuracy:.2%}")
    print(f"✅ Feature Importance:")
    
    feature_importance = pd.DataFrame({
        'Feature': features.columns,
        'Importance': model.feature_importances_
    }).sort_values('Importance', ascending=False)
    
    print(feature_importance.head(5))
    
    return model, le_priority, le_carrier, le_weather

# ============================================================================
# FEATURE 2: Dynamic Pricing Optimizer
# ============================================================================

def calculate_optimal_pricing(df):
    """
    Calculate optimal pricing for each route to maximize profitability
    Uses demand elasticity and cost structure
    """
    print("\n💰 Calculating Optimal Pricing...")
    
    # Group by route
    route_analysis = df.groupby(['Origin', 'Destination']).agg({
        'Order_Value_INR': 'mean',
        'Total_Cost': 'mean',
        'Profit_Margin_%': 'mean',
        'Order_ID': 'count',
        'Customer_Rating': 'mean'
    }).round(2)
    
    route_analysis.columns = ['Current_Price', 'Avg_Cost', 'Current_Margin', 
                              'Order_Count', 'Avg_Rating']
    
    # Calculate optimal price (target 25% margin)
    target_margin = 0.25
    route_analysis['Optimal_Price'] = route_analysis['Avg_Cost'] / (1 - target_margin)
    route_analysis['Price_Increase_%'] = (
        (route_analysis['Optimal_Price'] - route_analysis['Current_Price']) / 
        route_analysis['Current_Price'] * 100
    ).round(1)
    
    # Flag routes needing price adjustment
    route_analysis['Action'] = route_analysis['Price_Increase_%'].apply(
        lambda x: 'Increase Price' if x > 5 else ('Decrease Price' if x < -5 else 'OK')
    )
    
    # Calculate potential profit increase
    route_analysis['Monthly_Profit_Increase'] = (
        (route_analysis['Optimal_Price'] - route_analysis['Current_Price']) * 
        route_analysis['Order_Count']
    ).round(0)
    
    print("\n📊 Top 5 Routes for Price Optimization:")
    print(route_analysis.nlargest(5, 'Monthly_Profit_Increase')[
        ['Current_Price', 'Optimal_Price', 'Price_Increase_%', 'Monthly_Profit_Increase']
    ])
    
    total_opportunity = route_analysis['Monthly_Profit_Increase'].sum()
    print(f"\n💡 Total Monthly Profit Opportunity: ₹{total_opportunity:,.0f}")
    
    return route_analysis

# ============================================================================
# FEATURE 3: Intelligent Vehicle-Route Matching
# ============================================================================

def optimize_vehicle_assignment(orders_df, vehicles_df, routes_df):
    """
    Match optimal vehicle to each route based on multiple criteria
    Considers fuel efficiency, capacity, CO2 emissions
    """
    print("\n🚛 Optimizing Vehicle-Route Assignment...")
    
    # Merge order and route data
    df = orders_df.merge(routes_df[['Order_ID', 'Distance_KM', 'Weather_Impact']], 
                         on='Order_ID', how='left')
    
    recommendations = []
    
    for _, order in df.iterrows():
        # Get available vehicles at origin
        available = vehicles_df[
            (vehicles_df['Current_Location'] == order['Origin']) &
            (vehicles_df['Status'] == 'Available')
        ]
        
        if len(available) == 0:
            continue
        
        # Score vehicles
        available['Score'] = 0
        
        # Fuel efficiency score (40%)
        max_efficiency = available['Fuel_Efficiency_KM_per_L'].max()
        available['Efficiency_Score'] = (
            available['Fuel_Efficiency_KM_per_L'] / max_efficiency * 40
        )
        
        # Capacity utilization score (30%)
        # Assume 100kg average order weight
        order_weight = 100
        available['Capacity_Score'] = (
            (order_weight / available['Capacity_KG']).clip(0, 1) * 30
        )
        
        # CO2 emissions score (30%)
        min_emissions = available['CO2_Emissions_Kg_per_KM'].min()
        available['Emissions_Score'] = (
            (1 - available['CO2_Emissions_Kg_per_KM'] / available['CO2_Emissions_Kg_per_KM'].max()) * 30
        )
        
        available['Total_Score'] = (
            available['Efficiency_Score'] + 
            available['Capacity_Score'] + 
            available['Emissions_Score']
        )
        
        # Select best vehicle
        best_vehicle = available.nlargest(1, 'Total_Score').iloc[0]
        
        recommendations.append({
            'Order_ID': order['Order_ID'],
            'Route': f"{order['Origin']}-{order['Destination']}",
            'Distance_KM': order['Distance_KM'],
            'Recommended_Vehicle': best_vehicle['Vehicle_ID'],
            'Vehicle_Type': best_vehicle['Vehicle_Type'],
            'Fuel_Efficiency': best_vehicle['Fuel_Efficiency_KM_per_L'],
            'CO2_Saved_vs_Avg': (
                available['CO2_Emissions_Kg_per_KM'].mean() - 
                best_vehicle['CO2_Emissions_Kg_per_KM']
            ) * order['Distance_KM'],
            'Optimization_Score': best_vehicle['Total_Score']
        })
    
    recommendations_df = pd.DataFrame(recommendations)
    
    print(f"✅ Generated {len(recommendations_df)} vehicle recommendations")
    print(f"🌱 Total CO2 Savings Potential: {recommendations_df['CO2_Saved_vs_Avg'].sum():,.0f} kg")
    
    return recommendations_df

# ============================================================================
# FEATURE 4: Demand Forecasting
# ============================================================================

def forecast_demand(df):
    """
    Forecast order volumes by category and route
    Uses time series patterns for predictive planning
    """
    print("\n📈 Forecasting Future Demand...")
    
    # Convert order date to datetime
    df['Order_Date'] = pd.to_datetime(df['Order_Date'])
    df['Week'] = df['Order_Date'].dt.isocalendar().week
    
    # Weekly demand by category
    weekly_demand = df.groupby(['Week', 'Product_Category']).size().reset_index(name='Orders')
    
    # Train simple gradient boosting model
    features = weekly_demand[['Week']].values
    target = weekly_demand['Orders'].values
    
    model = GradientBoostingRegressor(n_estimators=50, random_state=42)
    model.fit(features, target)
    
    # Forecast next 4 weeks
    future_weeks = np.array([[w] for w in range(45, 49)])  # Assuming current week is 44
    predictions = model.predict(future_weeks)
    
    print("\n📊 4-Week Demand Forecast:")
    for week, pred in zip(future_weeks.flatten(), predictions):
        print(f"Week {week}: {pred:.0f} orders")
    
    total_forecast = predictions.sum()
    print(f"\n💡 Total Forecasted Orders (Next 4 Weeks): {total_forecast:.0f}")
    
    return predictions

# ============================================================================
# FEATURE 5: Customer Lifetime Value Calculator
# ============================================================================

def calculate_customer_ltv(orders_df, feedback_df):
    """
    Calculate Customer Lifetime Value by segment
    Helps prioritize high-value customer retention
    """
    print("\n👥 Calculating Customer Lifetime Value...")
    
    # Orders per customer segment
    segment_stats = orders_df.groupby('Customer_Segment').agg({
        'Order_Value_INR': ['mean', 'sum', 'count'],
        'Priority': lambda x: (x == 'Express').sum() / len(x) * 100
    }).round(2)
    
    # Merge with satisfaction data
    feedback_with_segment = feedback_df.merge(
        orders_df[['Order_ID', 'Customer_Segment']], 
        on='Order_ID', 
        how='left'
    )
    
    satisfaction = feedback_with_segment.groupby('Customer_Segment')['Rating'].mean()
    
    # Calculate LTV (simplified)
    # LTV = Avg Order Value × Orders per Year × Customer Lifespan × Retention Rate
    segment_stats['Avg_Order_Value'] = segment_stats[('Order_Value_INR', 'mean')]
    segment_stats['Orders_per_Month'] = segment_stats[('Order_Value_INR', 'count')] / 2  # 2 months of data
    segment_stats['Satisfaction_Score'] = satisfaction
    
    # Estimate retention rate based on satisfaction
    segment_stats['Estimated_Retention'] = (segment_stats['Satisfaction_Score'] / 5).clip(0.5, 0.95)
    
    # Estimate lifespan (years)
    segment_stats['Estimated_Lifespan_Years'] = segment_stats['Estimated_Retention'].apply(
        lambda x: 1 / (1 - x) if x < 1 else 10
    )
    
    # Calculate LTV
    segment_stats['Customer_LTV'] = (
        segment_stats['Avg_Order_Value'] * 
        segment_stats['Orders_per_Month'] * 12 * 
        segment_stats['Estimated_Lifespan_Years']
    ).round(0)
    
    print("\n📊 Customer Lifetime Value by Segment:")
    print(segment_stats[['Avg_Order_Value', 'Satisfaction_Score', 
                         'Estimated_Retention', 'Customer_LTV']])
    
    return segment_stats

# ============================================================================
# FEATURE 6: Route Clustering & Optimization
# ============================================================================

def cluster_similar_routes(routes_df):
    """
    Cluster similar routes for consolidated shipping
    Identifies opportunities for route optimization
    """
    print("\n🗺️ Clustering Routes for Consolidation...")
    
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler
    
    # Select features for clustering
    features = routes_df[['Distance_KM', 'Fuel_Consumption_L', 
                          'Traffic_Delay_Minutes', 'Toll_Charges_INR']]
    
    # Standardize features
    scaler = StandardScaler()
    features_scaled = scaler.fit_transform(features)
    
    # Apply K-means clustering
    kmeans = KMeans(n_clusters=5, random_state=42)
    routes_df['Route_Cluster'] = kmeans.fit_predict(features_scaled)
    
    # Analyze clusters
    cluster_analysis = routes_df.groupby('Route_Cluster').agg({
        'Distance_KM': 'mean',
        'Fuel_Consumption_L': 'mean',
        'Traffic_Delay_Minutes': 'mean',
        'Order_ID': 'count'
    }).round(2)
    
    cluster_analysis.columns = ['Avg_Distance', 'Avg_Fuel', 'Avg_Delay', 'Route_Count']
    
    print("\n📊 Route Clusters:")
    print(cluster_analysis)
    
    print("\n💡 Consolidation Opportunities:")
    print(f"Cluster 0: {cluster_analysis.loc[0, 'Route_Count']} routes - " + 
          "Potential for shared deliveries")
    
    return routes_df, cluster_analysis

# ============================================================================
# Main Demo Function
# ============================================================================

def demonstrate_advanced_features():
    """
    Main function to demonstrate all advanced features
    """
    print("="*70)
    print("🚀 SMARTROUTE ADVANCED FEATURES DEMONSTRATION")
    print("="*70)
    
    # Load data
    print("\n📂 Loading datasets...")
    orders = pd.read_csv('orders.csv')
    delivery_perf = pd.read_csv('delivery_performance.csv')
    routes = pd.read_csv('routes_distance.csv')
    costs = pd.read_csv('cost_breakdown.csv')
    vehicles = pd.read_csv('vehicle_fleet.csv')
    feedback = pd.read_csv('customer_feedback.csv')
    
    # Merge for comprehensive analysis
    df = orders.merge(delivery_perf, on='Order_ID', how='left')
    df = df.merge(routes, on='Order_ID', how='left')
    df = df.merge(costs, on='Order_ID', how='left')
    
    # Calculate additional fields
    cost_columns = ['Fuel_Cost', 'Labor_Cost', 'Vehicle_Maintenance', 
                   'Insurance', 'Packaging_Cost', 'Technology_Platform_Fee', 'Other_Overhead']
    df['Total_Cost'] = df[cost_columns].sum(axis=1)
    df['Profit_Margin_%'] = ((df['Order_Value_INR'] - df['Total_Cost']) / df['Order_Value_INR'] * 100)
    
    # Run all advanced features
    try:
        # Feature 1: ML Delay Prediction
        model, le_p, le_c, le_w = train_delay_prediction_model(df)
        
        # Feature 2: Dynamic Pricing
        pricing_recommendations = calculate_optimal_pricing(df)
        
        # Feature 3: Vehicle Optimization
        vehicle_recommendations = optimize_vehicle_assignment(orders, vehicles, routes)
        
        # Feature 4: Demand Forecasting
        demand_forecast = forecast_demand(orders)
        
        # Feature 5: Customer LTV
        ltv_analysis = calculate_customer_ltv(orders, feedback)
        
        # Feature 6: Route Clustering
        routes_clustered, cluster_summary = cluster_similar_routes(routes)
        
        print("\n" + "="*70)
        print("✅ ALL ADVANCED FEATURES DEMONSTRATED SUCCESSFULLY!")
        print("="*70)
        
    except Exception as e:
        print(f"\n⚠️ Error: {e}")
        print("Ensure all CSV files are in the correct directory")

if __name__ == "__main__":
    demonstrate_advanced_features()