import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings('ignore')

# Page Configuration
st.set_page_config(
    page_title="SmartRoute Profit Optimizer",
    page_icon="🚚",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better UI
st.markdown("""
    <style>
    .main-header {
        font-size: 3rem;
        font-weight: bold;
        background: linear-gradient(120deg, #2563eb, #7c3aed);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        text-align: center;
        padding: 1rem 0;
    }
    .metric-card {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem;
        border-radius: 10px;
        color: white;
        text-align: center;
    }
    .insight-box {
        background: #f8fafc;
        border-left: 4px solid #2563eb;
        padding: 1rem;
        margin: 1rem 0;
        border-radius: 5px;
        color: #1e293b;
    }
    </style>
""", unsafe_allow_html=True)

# Load Data Function with Error Handling
@st.cache_data
def load_data():
    try:
        orders = pd.read_csv('orders.csv')
        delivery_perf = pd.read_csv('delivery_performance.csv')
        routes = pd.read_csv('routes_distance.csv')
        costs = pd.read_csv('cost_breakdown.csv')
        vehicles = pd.read_csv('vehicle_fleet.csv')
        warehouse = pd.read_csv('warehouse_inventory.csv')
        feedback = pd.read_csv('customer_feedback.csv')
        
        return orders, delivery_perf, routes, costs, vehicles, warehouse, feedback
    except FileNotFoundError as e:
        st.error(f"⚠️ Error loading files: {e}. Please ensure all CSV files are in the same directory.")
        st.stop()

# Advanced Analytics Functions
def calculate_profitability_metrics(orders, delivery_perf, costs):
    """Calculate comprehensive profitability metrics"""
    # Merge datasets
    df = orders.merge(delivery_perf, on='Order_ID', how='left')
    df = df.merge(costs, on='Order_ID', how='left')
    
    # Calculate total cost
    cost_columns = ['Fuel_Cost', 'Labor_Cost', 'Vehicle_Maintenance', 
                   'Insurance', 'Packaging_Cost', 'Technology_Platform_Fee', 'Other_Overhead']
    df['Total_Cost'] = df[cost_columns].sum(axis=1)
    
    # Calculate profit margin
    df['Gross_Profit'] = df['Order_Value_INR'] - df['Total_Cost']
    df['Profit_Margin_%'] = (df['Gross_Profit'] / df['Order_Value_INR'] * 100).round(2)
    
    # Categorize profitability
    df['Profitability_Status'] = pd.cut(df['Profit_Margin_%'], 
                                         bins=[-np.inf, 0, 20, 40, np.inf],
                                         labels=['Loss', 'Low_Profit', 'Moderate_Profit', 'High_Profit'])
    
    # Calculate delay cost impact
    df['Delay_Days'] = df['Actual_Delivery_Days'] - df['Promised_Delivery_Days']
    df['Delay_Cost_Impact'] = df['Delay_Days'].apply(lambda x: max(0, x) * 50)  # ₹50 per day delay
    df['True_Cost'] = df['Total_Cost'] + df['Delay_Cost_Impact']
    df['True_Profit'] = df['Order_Value_INR'] - df['True_Cost']
    
    return df

def predict_delivery_risk(df, routes):
    """Predict delivery risk score based on multiple factors"""
    df = df.merge(routes[['Order_ID', 'Distance_KM', 'Traffic_Delay_Minutes', 'Weather_Impact']], 
                  on='Order_ID', how='left')
    
    # Risk scoring algorithm
    risk_score = 0
    
    # Distance risk (0-30 points)
    df['Distance_Risk'] = (df['Distance_KM'] / df['Distance_KM'].max() * 30).round(0)
    
    # Traffic risk (0-20 points)
    df['Traffic_Risk'] = (df['Traffic_Delay_Minutes'] / df['Traffic_Delay_Minutes'].max() * 20).round(0)
    
    # Weather risk (0-25 points)
    weather_map = {'None': 0, 'Light_Rain': 10, 'Heavy_Rain': 20, 'Fog': 25}
    df['Weather_Risk'] = df['Weather_Impact'].map(weather_map).fillna(0)
    
    # Priority risk (Express = higher risk due to tight deadlines)
    priority_map = {'Express': 15, 'Standard': 5, 'Economy': 0}
    df['Priority_Risk'] = df['Priority'].map(priority_map)
    
    # Carrier historical performance (0-10 points)
    carrier_perf = df.groupby('Carrier')['Delivery_Status'].apply(
        lambda x: (x == 'Severely-Delayed').sum() / len(x) * 10
    ).to_dict()
    df['Carrier_Risk'] = df['Carrier'].map(carrier_perf).fillna(5)
    
    # Total risk score (0-100)
    df['Delivery_Risk_Score'] = (df['Distance_Risk'] + df['Traffic_Risk'] + 
                                  df['Weather_Risk'] + df['Priority_Risk'] + df['Carrier_Risk'])
    
    # Risk category
    df['Risk_Category'] = pd.cut(df['Delivery_Risk_Score'], 
                                  bins=[0, 30, 60, 100],
                                  labels=['Low_Risk', 'Medium_Risk', 'High_Risk'])
    
    return df

def optimize_carrier_selection(df):
    """Recommend optimal carrier based on performance metrics"""
    carrier_stats = df.groupby('Carrier').agg({
        'Delivery_Status': lambda x: (x == 'On-Time').sum() / len(x) * 100,
        'Customer_Rating': 'mean',
        'Delivery_Cost_INR': 'mean',
        'Quality_Issue': lambda x: (x == 'Perfect').sum() / len(x) * 100
    }).round(2)
    
    carrier_stats.columns = ['On_Time_%', 'Avg_Rating', 'Avg_Cost', 'Perfect_Quality_%']
    
    # Calculate composite score (higher is better)
    carrier_stats['Performance_Score'] = (
        carrier_stats['On_Time_%'] * 0.4 +
        carrier_stats['Avg_Rating'] * 20 * 0.3 +
        carrier_stats['Perfect_Quality_%'] * 0.3
    ).round(2)
    
    return carrier_stats.sort_values('Performance_Score', ascending=False)

def calculate_carbon_footprint(df, routes, vehicles):
    """Calculate environmental impact"""
    df = df.merge(routes[['Order_ID', 'Distance_KM', 'Fuel_Consumption_L']], 
                  on='Order_ID', how='left')
    
    # CO2 emissions (kg) = Fuel consumed (L) × 2.31 (kg CO2 per liter of diesel)
    df['CO2_Emissions_KG'] = df['Fuel_Consumption_L'] * 2.31
    
    # Cost per kg of CO2 (carbon credit price ≈ ₹2)
    df['Carbon_Cost'] = df['CO2_Emissions_KG'] * 2
    
    return df

# Main Application
def main():
    # Header
    st.markdown('<h1 class="main-header">🚚 SmartRoute Profit Optimizer</h1>', unsafe_allow_html=True)
    st.markdown("### *Transforming NexGen Logistics Through Predictive Analytics*")
    st.markdown("---")
    
    # Load data
    with st.spinner("📊 Loading and analyzing data..."):
        orders, delivery_perf, routes, costs, vehicles, warehouse, feedback = load_data()
        
        # Calculate comprehensive metrics
        df = calculate_profitability_metrics(orders, delivery_perf, costs)
        df = predict_delivery_risk(df, routes)
        df = calculate_carbon_footprint(df, routes, vehicles)
    
    # Sidebar Navigation
    st.sidebar.title("🎯 Navigation")
    page = st.sidebar.radio(
        "Select Analysis Module:",
        ["🏠 Executive Dashboard", 
         "💰 Profitability Analysis", 
         "⚠️ Delivery Risk Predictor",
         "🚛 Smart Carrier Optimizer",
         "🌱 Sustainability Tracker",
         "🔮 What-If Simulator",
         "📊 Order Deep Dive"]
    )
    
    # Filters in Sidebar
    st.sidebar.markdown("---")
    st.sidebar.subheader("🔍 Filters")
    
    priority_filter = st.sidebar.multiselect(
        "Priority",
        options=df['Priority'].unique(),
        default=df['Priority'].unique()
    )
    
    carrier_filter = st.sidebar.multiselect(
        "Carrier",
        options=df['Carrier'].unique(),
        default=df['Carrier'].unique()
    )
    
    status_filter = st.sidebar.multiselect(
        "Delivery Status",
        options=df['Delivery_Status'].unique(),
        default=df['Delivery_Status'].unique()
    )
    
    # Apply filters
    filtered_df = df[
        (df['Priority'].isin(priority_filter)) &
        (df['Carrier'].isin(carrier_filter)) &
        (df['Delivery_Status'].isin(status_filter))
    ]
    
    # Page Routing
    if page == "🏠 Executive Dashboard":
        show_executive_dashboard(filtered_df, df)
    elif page == "💰 Profitability Analysis":
        show_profitability_analysis(filtered_df)
    elif page == "⚠️ Delivery Risk Predictor":
        show_delivery_risk_predictor(filtered_df)
    elif page == "🚛 Smart Carrier Optimizer":
        show_carrier_optimizer(filtered_df)
    elif page == "🌱 Sustainability Tracker":
        show_sustainability_tracker(filtered_df)
    elif page == "🔮 What-If Simulator":
        show_whatif_simulator(df, vehicles)
    else:
        show_order_deep_dive(filtered_df, feedback)

def show_executive_dashboard(filtered_df, full_df):
    """Executive Summary Dashboard"""
    st.header("📊 Executive Dashboard")
    st.markdown("*Real-time operational intelligence and KPIs*")
    
    # Key Metrics Row
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        total_revenue = filtered_df['Order_Value_INR'].sum()
        st.metric("💵 Total Revenue", f"₹{total_revenue:,.0f}")
    
    with col2:
        total_profit = filtered_df['True_Profit'].sum()
        profit_change = (total_profit / total_revenue * 100) if total_revenue > 0 else 0
        st.metric("💰 Net Profit", f"₹{total_profit:,.0f}", f"{profit_change:.1f}%")
    
    with col3:
        avg_margin = filtered_df['Profit_Margin_%'].mean()
        st.metric("📈 Avg Margin", f"{avg_margin:.1f}%")
    
    with col4:
        ontime_rate = (filtered_df['Delivery_Status'] == 'On-Time').sum() / len(filtered_df) * 100
        st.metric("✅ On-Time Delivery", f"{ontime_rate:.1f}%")
    
    st.markdown("---")
    
    # Critical Insights
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("🚨 Critical Insights")
        
        # Loss-making orders
        loss_orders = (filtered_df['Profit_Margin_%'] < 0).sum()
        loss_pct = loss_orders / len(filtered_df) * 100
        
        st.markdown(f"""
        <div class="insight-box">
        <b style="color: #dc2626;">⚠️ Profitability Alert</b><br>
        <span style="color: #1e293b;">{loss_orders} orders ({loss_pct:.1f}%) are operating at a <b>LOSS</b><br>
        Potential savings: <b>₹{abs(filtered_df[filtered_df['Profit_Margin_%'] < 0]['Gross_Profit'].sum()):,.0f}</b></span>
        </div>
        """, unsafe_allow_html=True)
        
        # Delay impact
        severe_delays = (filtered_df['Delivery_Status'] == 'Severely-Delayed').sum()
        delay_cost = filtered_df['Delay_Cost_Impact'].sum()
        
        st.markdown(f"""
        <div class="insight-box">
        <b style="color: #dc2626;">⏰ Delivery Performance</b><br>
        <span style="color: #1e293b;">{severe_delays} severe delays costing <b>₹{delay_cost:,.0f}</b> in hidden costs<br>
        Average delay: <b>{filtered_df['Delay_Days'].mean():.1f} days</b></span>
        </div>
        """, unsafe_allow_html=True)
        
        # High-risk orders
        high_risk = (filtered_df['Risk_Category'] == 'High_Risk').sum()
        high_risk_pct = high_risk / len(filtered_df) * 100
        
        st.markdown(f"""
        <div class="insight-box">
        <b style="color: #dc2626;">⚠️ Risk Alert</b><br>
        <span style="color: #1e293b;">{high_risk} orders ({high_risk_pct:.1f}%) are <b>HIGH RISK</b> for delays<br>
        Proactive intervention recommended</span>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.subheader("🎯 Recommendations")
        
        # Top loss-making routes
        loss_routes = filtered_df[filtered_df['Profit_Margin_%'] < 0].groupby('Destination')['Gross_Profit'].sum().sort_values().head(3)
        
        st.markdown("**🔴 Stop Serving These Routes (Unprofitable):**")
        for route, loss in loss_routes.items():
            st.write(f"- {route}: Loss of ₹{abs(loss):,.0f}")
        
        st.markdown("**✅ Recommended Actions:**")
        st.write("1. 📈 Increase pricing by 15-20% for loss-making routes")
        st.write("2. 🚛 Switch to lower-cost carriers for standard deliveries")
        st.write("3. ⚡ Consolidate shipments to reduce per-order costs")
        st.write("4. 🎯 Focus on high-margin product categories")
    
    st.markdown("---")
    
    # Visualizations
    col1, col2 = st.columns(2)
    
    with col1:
        # Profitability Distribution
        fig = px.histogram(
            filtered_df, 
            x='Profit_Margin_%',
            nbins=30,
            title='📊 Profit Margin Distribution',
            color_discrete_sequence=['#2563eb']
        )
        fig.add_vline(x=0, line_dash="dash", line_color="red", annotation_text="Break-even")
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        # Delivery Status Breakdown
        status_counts = filtered_df['Delivery_Status'].value_counts()
        fig = px.pie(
            values=status_counts.values,
            names=status_counts.index,
            title='🚚 Delivery Performance Status',
            color_discrete_sequence=px.colors.sequential.RdBu
        )
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)
    
    # Profitability by Carrier
    st.subheader("💼 Carrier Performance Comparison")
    carrier_profit = filtered_df.groupby('Carrier').agg({
        'Gross_Profit': 'sum',
        'Order_ID': 'count',
        'Delivery_Status': lambda x: (x == 'On-Time').sum() / len(x) * 100
    }).round(2)
    carrier_profit.columns = ['Total_Profit', 'Order_Count', 'On_Time_%']
    carrier_profit['Avg_Profit_per_Order'] = (carrier_profit['Total_Profit'] / carrier_profit['Order_Count']).round(2)
    
    fig = px.bar(
        carrier_profit.reset_index(),
        x='Carrier',
        y='Avg_Profit_per_Order',
        color='On_Time_%',
        title='Average Profit per Order by Carrier',
        color_continuous_scale='RdYlGn',
        text='Avg_Profit_per_Order'
    )
    fig.update_layout(height=400)
    st.plotly_chart(fig, use_container_width=True)

def show_profitability_analysis(filtered_df):
    """Detailed Profitability Analysis"""
    st.header("💰 Profitability Deep Dive")
    
    # Summary Metrics
    col1, col2, col3 = st.columns(3)
    
    with col1:
        profitable_orders = (filtered_df['Profit_Margin_%'] > 0).sum()
        st.metric("✅ Profitable Orders", f"{profitable_orders} / {len(filtered_df)}")
    
    with col2:
        avg_profit = filtered_df[filtered_df['Profit_Margin_%'] > 0]['Gross_Profit'].mean()
        st.metric("💵 Avg Profit (Profitable)", f"₹{avg_profit:,.0f}")
    
    with col3:
        total_loss = filtered_df[filtered_df['Profit_Margin_%'] < 0]['Gross_Profit'].sum()
        st.metric("🔴 Total Losses", f"₹{abs(total_loss):,.0f}")
    
    st.markdown("---")
    
    # Profitability Heatmap
    st.subheader("🗺️ Profitability Heatmap by Route & Priority")
    
    pivot_data = filtered_df.pivot_table(
        values='Profit_Margin_%',
        index='Destination',
        columns='Priority',
        aggfunc='mean'
    ).fillna(0)
    
    fig = px.imshow(
        pivot_data,
        labels=dict(x="Priority", y="Destination", color="Profit Margin %"),
        title="Profit Margin by Destination & Priority",
        color_continuous_scale='RdYlGn',
        aspect="auto"
    )
    fig.update_layout(height=500)
    st.plotly_chart(fig, use_container_width=True)
    
    # Cost Breakdown Analysis
    st.subheader("📊 Cost Component Analysis")
    
    cost_cols = ['Fuel_Cost', 'Labor_Cost', 'Vehicle_Maintenance', 
                 'Insurance', 'Packaging_Cost', 'Technology_Platform_Fee', 'Other_Overhead']
    avg_costs = filtered_df[cost_cols].mean().sort_values(ascending=False)
    
    fig = px.bar(
        x=avg_costs.values,
        y=avg_costs.index,
        orientation='h',
        title='Average Cost Components per Order',
        labels={'x': 'Average Cost (₹)', 'y': 'Cost Component'},
        color=avg_costs.values,
        color_continuous_scale='Reds'
    )
    fig.update_layout(height=400, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)
    
    # Top Profitable vs Loss-Making Orders
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("🌟 Top 10 Most Profitable Orders")
        top_profit = filtered_df.nlargest(10, 'Gross_Profit')[
            ['Order_ID', 'Destination', 'Priority', 'Order_Value_INR', 'Gross_Profit', 'Profit_Margin_%']
        ]
        st.dataframe(top_profit, use_container_width=True)
    
    with col2:
        st.subheader("🔻 Top 10 Loss-Making Orders")
        top_loss = filtered_df.nsmallest(10, 'Gross_Profit')[
            ['Order_ID', 'Destination', 'Priority', 'Order_Value_INR', 'Gross_Profit', 'Profit_Margin_%']
        ]
        st.dataframe(top_loss, use_container_width=True)

def show_delivery_risk_predictor(filtered_df):
    """Delivery Risk Prediction Module"""
    st.header("⚠️ Delivery Risk Predictor")
    st.markdown("*Proactive delay prediction using ML-based risk scoring*")
    
    # Risk Distribution
    col1, col2, col3 = st.columns(3)
    
    risk_counts = filtered_df['Risk_Category'].value_counts()
    
    with col1:
        low_risk = risk_counts.get('Low_Risk', 0)
        st.metric("🟢 Low Risk", f"{low_risk} orders")
    
    with col2:
        med_risk = risk_counts.get('Medium_Risk', 0)
        st.metric("🟡 Medium Risk", f"{med_risk} orders")
    
    with col3:
        high_risk = risk_counts.get('High_Risk', 0)
        st.metric("🔴 High Risk", f"{high_risk} orders")
    
    st.markdown("---")
    
    # Risk Score Distribution
    fig = px.box(
        filtered_df,
        x='Risk_Category',
        y='Delivery_Risk_Score',
        color='Risk_Category',
        title='Risk Score Distribution by Category',
        color_discrete_map={'Low_Risk': 'green', 'Medium_Risk': 'orange', 'High_Risk': 'red'}
    )
    fig.update_layout(height=400)
    st.plotly_chart(fig, use_container_width=True)
    
    # Risk Factors Breakdown
    st.subheader("🔍 Risk Factor Contribution")
    
    risk_factors = ['Distance_Risk', 'Traffic_Risk', 'Weather_Risk', 'Priority_Risk', 'Carrier_Risk']
    avg_risk_contrib = filtered_df[risk_factors].mean()
    
    fig = go.Figure(data=[
        go.Bar(
            x=avg_risk_contrib.index,
            y=avg_risk_contrib.values,
            marker_color=['#3b82f6', '#8b5cf6', '#10b981', '#f59e0b', '#ef4444']
        )
    ])
    fig.update_layout(
        title='Average Risk Contribution by Factor',
        xaxis_title='Risk Factor',
        yaxis_title='Risk Score',
        height=400
    )
    st.plotly_chart(fig, use_container_width=True)
    
    # High-Risk Orders Alert
    st.subheader("🚨 High-Risk Orders Requiring Attention")
    
    high_risk_orders = filtered_df[filtered_df['Risk_Category'] == 'High_Risk'].sort_values('Delivery_Risk_Score', ascending=False)
    
    if len(high_risk_orders) > 0:
        # Check which columns are available
        available_cols = ['Order_ID', 'Destination', 'Priority', 'Carrier', 'Delivery_Risk_Score']
        optional_cols = ['Distance_KM', 'Traffic_Delay_Minutes', 'Weather_Impact']
        
        for col in optional_cols:
            if col in high_risk_orders.columns:
                available_cols.append(col)
        
        st.dataframe(high_risk_orders[available_cols].head(20), use_container_width=True)
        
        # Download high-risk orders
        csv = high_risk_orders.to_csv(index=False)
        st.download_button(
            label="📥 Download High-Risk Orders CSV",
            data=csv,
            file_name="high_risk_orders.csv",
            mime="text/csv"
        )
    else:
        st.success("✅ No high-risk orders detected!")
    
    # Predictive Insights
    st.subheader("💡 Predictive Insights")
    
    # Correlation between risk and actual delays
    actual_delays = filtered_df['Delivery_Status'].map({
        'On-Time': 0,
        'Slightly-Delayed': 1,
        'Severely-Delayed': 2
    })
    
    if 'Delivery_Risk_Score' in filtered_df.columns and len(filtered_df) > 0:
        fig = px.scatter(
            filtered_df,
            x='Delivery_Risk_Score',
            y=actual_delays,
            color='Risk_Category',
            title='Risk Score vs Actual Delivery Performance',
            labels={'y': 'Actual Delay Severity', 'x': 'Predicted Risk Score'},
            trendline="ols"
        )
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("📊 Predictive insights require risk score data")

def show_carrier_optimizer(filtered_df):
    """Smart Carrier Selection Optimizer"""
    st.header("🚛 Smart Carrier Optimizer")
    st.markdown("*Data-driven carrier selection for optimal performance*")
    
    # Calculate carrier performance
    carrier_stats = optimize_carrier_selection(filtered_df)
    
    st.subheader("🏆 Carrier Performance Rankings")
    
    # Display rankings
    carrier_stats_display = carrier_stats.reset_index()
    carrier_stats_display['Rank'] = range(1, len(carrier_stats_display) + 1)
    
    st.dataframe(
        carrier_stats_display[['Rank', 'Carrier', 'Performance_Score', 'On_Time_%', 
                               'Avg_Rating', 'Perfect_Quality_%', 'Avg_Cost']].style.background_gradient(
            subset=['Performance_Score'], cmap='RdYlGn'
        ),
        use_container_width=True
    )
    
    st.markdown("---")
    
    # Carrier Comparison Radar Chart
    st.subheader("📊 Multi-Dimensional Carrier Comparison")
    
    fig = go.Figure()
    
    for carrier in carrier_stats.index[:5]:  # Top 5 carriers
        fig.add_trace(go.Scatterpolar(
            r=[
                carrier_stats.loc[carrier, 'On_Time_%'],
                carrier_stats.loc[carrier, 'Avg_Rating'] * 20,
                carrier_stats.loc[carrier, 'Perfect_Quality_%'],
                100 - (carrier_stats.loc[carrier, 'Avg_Cost'] / carrier_stats['Avg_Cost'].max() * 100)
            ],
            theta=['On-Time %', 'Avg Rating', 'Quality %', 'Cost Efficiency'],
            fill='toself',
            name=carrier
        ))
    
    fig.update_layout(
        polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
        showlegend=True,
        title='Carrier Performance Radar Chart',
        height=500
    )
    st.plotly_chart(fig, use_container_width=True)
    
    # Cost vs Performance Analysis
    st.subheader("💰 Cost vs Performance Trade-off")
    
    fig = px.scatter(
        carrier_stats.reset_index(),
        x='Avg_Cost',
        y='Performance_Score',
        size='On_Time_%',
        color='Avg_Rating',
        text='Carrier',
        title='Cost vs Performance Analysis',
        labels={'Avg_Cost': 'Average Cost per Delivery (₹)', 
                'Performance_Score': 'Performance Score'},
        color_continuous_scale='Viridis'
    )
    fig.update_traces(textposition='top center')
    fig.update_layout(height=500)
    st.plotly_chart(fig, use_container_width=True)
    
    # Recommendations
    st.subheader("✅ Smart Recommendations")
    
    best_carrier = carrier_stats.index[0]
    worst_carrier = carrier_stats.index[-1]
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.success(f"""
        **🏆 Best Performer: {best_carrier}**
        - Performance Score: {carrier_stats.loc[best_carrier, 'Performance_Score']:.1f}
        - On-Time Rate: {carrier_stats.loc[best_carrier, 'On_Time_%']:.1f}%
        - Avg Rating: {carrier_stats.loc[best_carrier, 'Avg_Rating']:.1f}⭐
        
        **Recommendation:** Prioritize for Express & High-Value shipments
        """)
    
    with col2:
        st.warning(f"""
        **⚠️ Needs Improvement: {worst_carrier}**
        - Performance Score: {carrier_stats.loc[worst_carrier, 'Performance_Score']:.1f}
        - On-Time Rate: {carrier_stats.loc[worst_carrier, 'On_Time_%']:.1f}%
        - Avg Rating: {carrier_stats.loc[worst_carrier, 'Avg_Rating']:.1f}⭐
        
        **Recommendation:** Use only for Economy shipments or re-negotiate terms
        """)

def show_sustainability_tracker(filtered_df):
    """Environmental Impact & Sustainability Dashboard"""
    st.header("🌱 Sustainability Tracker")
    st.markdown("*Track and optimize carbon footprint for green logistics*")
    
    # Check if required columns exist
    if 'CO2_Emissions_KG' not in filtered_df.columns:
        st.warning("⚠️ Carbon footprint data not available. Please ensure the data processing includes CO2 calculations.")
        return
    
    # Key Metrics
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        total_co2 = filtered_df['CO2_Emissions_KG'].sum()
        st.metric("🌍 Total CO2 Emissions", f"{total_co2:,.0f} kg")
    
    with col2:
        avg_co2_per_order = filtered_df['CO2_Emissions_KG'].mean()
        st.metric("📦 Avg CO2 per Order", f"{avg_co2_per_order:.1f} kg")
    
    with col3:
        carbon_cost = filtered_df['Carbon_Cost'].sum() if 'Carbon_Cost' in filtered_df.columns else 0
        st.metric("💰 Carbon Cost", f"₹{carbon_cost:,.0f}")
    
    with col4:
        total_distance = filtered_df['Distance_KM'].sum() if 'Distance_KM' in filtered_df.columns else 0
        st.metric("🛣️ Total Distance", f"{total_distance:,.0f} km")
    
    st.markdown("---")
    
    # CO2 Emissions by Category
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("📊 Emissions by Product Category")
        category_emissions = filtered_df.groupby('Product_Category')['CO2_Emissions_KG'].sum().sort_values(ascending=False)
        
        fig = px.bar(
            x=category_emissions.values,
            y=category_emissions.index,
            orientation='h',
            title='CO2 Emissions by Product Category',
            labels={'x': 'CO2 Emissions (kg)', 'y': 'Product Category'},
            color=category_emissions.values,
            color_continuous_scale='Reds'
        )
        fig.update_layout(height=400, showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        st.subheader("🗺️ Emissions by Route Type")
        
        # Categorize routes
        filtered_df['Route_Type'] = filtered_df['Destination'].apply(
            lambda x: 'International' if x in ['Singapore', 'Dubai', 'Hong Kong', 'Bangkok'] else 'Domestic'
        )
        
        route_emissions = filtered_df.groupby('Route_Type')['CO2_Emissions_KG'].sum()
        
        fig = px.pie(
            values=route_emissions.values,
            names=route_emissions.index,
            title='CO2 Distribution: Domestic vs International',
            color_discrete_sequence=['#10b981', '#ef4444']
        )
        fig.update_layout(height=400)
        st.plotly_chart(fig, use_container_width=True)
    
    # Emissions Trend Over Time
    st.subheader("📈 Emissions Trend Analysis")
    
    filtered_df['Order_Month'] = pd.to_datetime(filtered_df['Order_Date']).dt.to_period('M').astype(str)
    monthly_emissions = filtered_df.groupby('Order_Month').agg({
        'CO2_Emissions_KG': 'sum',
        'Order_ID': 'count'
    }).reset_index()
    monthly_emissions.columns = ['Month', 'Total_CO2', 'Order_Count']
    monthly_emissions['CO2_per_Order'] = monthly_emissions['Total_CO2'] / monthly_emissions['Order_Count']
    
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    
    fig.add_trace(
        go.Bar(x=monthly_emissions['Month'], y=monthly_emissions['Total_CO2'], 
               name='Total CO2', marker_color='#ef4444'),
        secondary_y=False
    )
    
    fig.add_trace(
        go.Scatter(x=monthly_emissions['Month'], y=monthly_emissions['CO2_per_Order'], 
                   name='CO2 per Order', mode='lines+markers', 
                   marker_color='#10b981', line=dict(width=3)),
        secondary_y=True
    )
    
    fig.update_layout(title='Monthly CO2 Emissions Trend', height=400)
    fig.update_xaxes(title_text='Month')
    fig.update_yaxes(title_text='Total CO2 (kg)', secondary_y=False)
    fig.update_yaxes(title_text='CO2 per Order (kg)', secondary_y=True)
    
    st.plotly_chart(fig, use_container_width=True)
    
    # Green Logistics Recommendations
    st.subheader("♻️ Green Logistics Action Plan")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("""
        **🎯 Quick Wins (Reduce 10-15% emissions):**
        - ✅ Consolidate shipments to same destinations
        - ✅ Optimize route planning to reduce distance
        - ✅ Prefer fuel-efficient vehicles for long routes
        - ✅ Switch to electric bikes for short urban deliveries
        """)
    
    with col2:
        st.markdown("""
        **🚀 Long-term Initiatives (Reduce 25-30% emissions):**
        - 🔋 Invest in electric/hybrid fleet
        - 📦 Implement smart packaging to reduce weight
        - 🌐 Open regional distribution centers
        - 🤝 Partner with carbon offset programs
        """)
    
    # Carbon Offset Calculator
    st.subheader("🌳 Carbon Offset Calculator")
    
    trees_needed = total_co2 / 21  # 1 tree absorbs ~21 kg CO2/year
    
    st.info(f"""
    **To offset {total_co2:,.0f} kg of CO2 emissions:**
    - 🌳 Plant approximately **{trees_needed:,.0f} trees**
    - 💰 Or invest **₹{carbon_cost:,.0f}** in carbon credits
    - ⚡ Or switch to renewable energy for operations
    """)

def show_whatif_simulator(df, vehicles):
    """Interactive What-If Scenario Simulator"""
    st.header("🔮 What-If Scenario Simulator")
    st.markdown("*Model different strategies and see the impact before implementation*")
    
    st.subheader("🎛️ Configure Your Scenario")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        price_increase = st.slider(
            "📈 Price Increase (%)",
            min_value=0,
            max_value=50,
            value=0,
            step=5,
            help="Simulate impact of increasing prices"
        )
    
    with col2:
        cost_reduction = st.slider(
            "💰 Cost Reduction (%)",
            min_value=0,
            max_value=30,
            value=0,
            step=5,
            help="Simulate impact of operational efficiency improvements"
        )
    
    with col3:
        eliminate_losses = st.checkbox(
            "🚫 Eliminate Loss-Making Orders",
            value=False,
            help="Remove all unprofitable orders"
        )
    
    # Calculate scenario impact
    scenario_df = df.copy()
    
    # Apply price increase
    scenario_df['New_Order_Value'] = scenario_df['Order_Value_INR'] * (1 + price_increase/100)
    
    # Apply cost reduction
    scenario_df['New_Total_Cost'] = scenario_df['True_Cost'] * (1 - cost_reduction/100)
    
    # Calculate new metrics
    scenario_df['New_Profit'] = scenario_df['New_Order_Value'] - scenario_df['New_Total_Cost']
    scenario_df['New_Margin_%'] = (scenario_df['New_Profit'] / scenario_df['New_Order_Value'] * 100)
    
    # Eliminate losses if selected
    if eliminate_losses:
        scenario_df = scenario_df[scenario_df['New_Margin_%'] > 0]
    
    st.markdown("---")
    
    # Results Comparison
    st.subheader("📊 Scenario Impact Analysis")
    
    col1, col2, col3, col4 = st.columns(4)
    
    # Current State
    current_revenue = df['Order_Value_INR'].sum()
    current_profit = df['True_Profit'].sum()
    current_margin = (current_profit / current_revenue * 100) if current_revenue > 0 else 0
    current_orders = len(df)
    
    # Scenario State
    new_revenue = scenario_df['New_Order_Value'].sum()
    new_profit = scenario_df['New_Profit'].sum()
    new_margin = (new_profit / new_revenue * 100) if new_revenue > 0 else 0
    new_orders = len(scenario_df)
    
    with col1:
        revenue_change = ((new_revenue - current_revenue) / current_revenue * 100) if current_revenue > 0 else 0
        st.metric(
            "💵 Total Revenue",
            f"₹{new_revenue:,.0f}",
            f"{revenue_change:+.1f}%"
        )
    
    with col2:
        profit_change = ((new_profit - current_profit) / abs(current_profit) * 100) if current_profit != 0 else 0
        st.metric(
            "💰 Net Profit",
            f"₹{new_profit:,.0f}",
            f"{profit_change:+.1f}%"
        )
    
    with col3:
        margin_change = new_margin - current_margin
        st.metric(
            "📈 Profit Margin",
            f"{new_margin:.1f}%",
            f"{margin_change:+.1f}pp"
        )
    
    with col4:
        order_change = new_orders - current_orders
        st.metric(
            "📦 Active Orders",
            f"{new_orders}",
            f"{order_change:+d}"
        )
    
    # Visual Comparison
    st.subheader("📊 Before vs After Comparison")
    
    comparison_data = pd.DataFrame({
        'Scenario': ['Current State', 'New Scenario'],
        'Revenue': [current_revenue, new_revenue],
        'Profit': [current_profit, new_profit],
        'Margin_%': [current_margin, new_margin]
    })
    
    fig = make_subplots(
        rows=1, cols=2,
        subplot_titles=('Revenue & Profit Comparison', 'Profit Margin Comparison')
    )
    
    fig.add_trace(
        go.Bar(x=comparison_data['Scenario'], y=comparison_data['Revenue'], 
               name='Revenue', marker_color='#3b82f6'),
        row=1, col=1
    )
    
    fig.add_trace(
        go.Bar(x=comparison_data['Scenario'], y=comparison_data['Profit'], 
               name='Profit', marker_color='#10b981'),
        row=1, col=1
    )
    
    fig.add_trace(
        go.Bar(x=comparison_data['Scenario'], y=comparison_data['Margin_%'], 
               name='Margin %', marker_color='#f59e0b', showlegend=False),
        row=1, col=2
    )
    
    fig.update_layout(height=400, showlegend=True)
    st.plotly_chart(fig, use_container_width=True)
    
    # ROI Calculation
    st.subheader("💡 Return on Investment (ROI)")
    
    if price_increase > 0 or cost_reduction > 0:
        implementation_cost = 50000  # Base implementation cost
        
        if cost_reduction > 0:
            implementation_cost += cost_reduction * 10000  # Cost of efficiency improvements
        
        annual_benefit = (new_profit - current_profit) * 12  # Assuming monthly data
        roi_months = implementation_cost / (annual_benefit / 12) if annual_benefit > 0 else 0
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.metric("💰 Implementation Cost", f"₹{implementation_cost:,.0f}")
            st.metric("📈 Annual Benefit", f"₹{annual_benefit:,.0f}")
        
        with col2:
            st.metric("⏱️ Payback Period", f"{roi_months:.1f} months")
            roi_pct = (annual_benefit / implementation_cost * 100) if implementation_cost > 0 else 0
            st.metric("📊 ROI", f"{roi_pct:.0f}%")
    
    # Actionable Insights
    st.subheader("🎯 Key Insights & Recommendations")
    
    if new_profit > current_profit:
        st.success(f"""
        ✅ **This scenario is VIABLE!**
        - Profit increase: ₹{(new_profit - current_profit):,.0f}
        - Margin improvement: {(new_margin - current_margin):.1f} percentage points
        - Recommended for implementation
        """)
    else:
        st.warning("""
        ⚠️ **This scenario needs refinement**
        - Consider adjusting parameters
        - Balance price increases with customer retention
        - Focus on cost optimization strategies
        """)

def show_order_deep_dive(filtered_df, feedback):
    """Individual Order Analysis"""
    st.header("📊 Order Deep Dive")
    st.markdown("*Detailed analysis of individual orders*")
    
    # Order Selection
    order_id = st.selectbox(
        "🔍 Select Order ID",
        options=filtered_df['Order_ID'].unique()
    )
    
    if order_id:
        order = filtered_df[filtered_df['Order_ID'] == order_id].iloc[0]
        
        st.markdown("---")
        
        # Order Summary
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("💵 Order Value", f"₹{order['Order_Value_INR']:,.2f}")
        
        with col2:
            st.metric("💰 Profit", f"₹{order['True_Profit']:,.2f}")
        
        with col3:
            st.metric("📈 Margin", f"{order['Profit_Margin_%']:.1f}%")
        
        with col4:
            rating = order.get('Customer_Rating', 'N/A')
            st.metric("⭐ Rating", f"{rating}/5")
        
        # Order Details
        st.subheader("📋 Order Details")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown(f"""
            **Basic Information:**
            - **Order Date:** {order['Order_Date']}
            - **Customer Segment:** {order['Customer_Segment']}
            - **Priority:** {order['Priority']}
            - **Product Category:** {order['Product_Category']}
            - **Special Handling:** {order['Special_Handling']}
            """)
        
        with col2:
            route_info = f"""
            **Route Information:**
            - **Origin:** {order['Origin']}
            - **Destination:** {order['Destination']}
            """
            
            if 'Distance_KM' in order.index:
                route_info += f"- **Distance:** {order['Distance_KM']:.1f} km\n"
            
            route_info += f"- **Carrier:** {order['Carrier']}\n"
            
            if 'Weather_Impact' in order.index:
                route_info += f"- **Weather Impact:** {order['Weather_Impact']}\n"
            
            st.markdown(route_info)
        # Delivery Performance
        st.subheader("🚚 Delivery Performance")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            st.metric("⏱️ Promised Days", order['Promised_Delivery_Days'])
        
        with col2:
            st.metric("📅 Actual Days", order['Actual_Delivery_Days'])
        
        with col3:
            delay = order['Delay_Days']
            st.metric("⚠️ Delay", f"{delay} days", 
                     delta=f"{delay} days" if delay > 0 else "On Time",
                     delta_color="inverse")
        
        # Status and Quality
        col1, col2, col3 = st.columns(3)
        
        with col1:
            status_color = {
                'On-Time': '🟢',
                'Slightly-Delayed': '🟡',
                'Severely-Delayed': '🔴'
            }
            st.markdown(f"**Status:** {status_color.get(order['Delivery_Status'], '⚪')} {order['Delivery_Status']}")
        
        with col2:
            st.markdown(f"**Quality:** {order['Quality_Issue']}")
        
        with col3:
            st.markdown(f"**Risk Level:** {order['Risk_Category']}")
        
        # Cost Breakdown
        st.subheader("💰 Cost Breakdown")
        
        cost_data = {}
        
        # Add costs if columns exist
        if 'Fuel_Cost' in order.index:
            cost_data['Fuel'] = order['Fuel_Cost']
        if 'Labor_Cost' in order.index:
            cost_data['Labor'] = order['Labor_Cost']
        if 'Vehicle_Maintenance' in order.index:
            cost_data['Maintenance'] = order['Vehicle_Maintenance']
        if 'Insurance' in order.index:
            cost_data['Insurance'] = order['Insurance']
        if 'Packaging_Cost' in order.index:
            cost_data['Packaging'] = order['Packaging_Cost']
        if 'Technology_Platform_Fee' in order.index:
            cost_data['Platform Fee'] = order['Technology_Platform_Fee']
        if 'Other_Overhead' in order.index:
            cost_data['Other'] = order['Other_Overhead']
        if 'Delay_Cost_Impact' in order.index:
            cost_data['Delay Cost'] = order['Delay_Cost_Impact']
        
        if cost_data:
            fig = px.pie(
                values=list(cost_data.values()),
                names=list(cost_data.keys()),
                title=f'Cost Distribution (Total: ₹{sum(cost_data.values()):,.2f})',
                color_discrete_sequence=px.colors.sequential.RdBu
            )
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Cost breakdown data not available for this order")
        
        # Customer Feedback
        st.subheader("💬 Customer Feedback")
        
        order_feedback = feedback[feedback['Order_ID'] == order_id]
        
        if not order_feedback.empty:
            fb = order_feedback.iloc[0]
            
            col1, col2 = st.columns([2, 1])
            
            with col1:
                st.markdown(f"**Feedback:** {fb['Feedback_Text']}")
                st.markdown(f"**Issue Category:** {fb['Issue_Category']}")
            
            with col2:
                st.metric("⭐ Rating", f"{fb['Rating']}/5")
                recommend = "✅ Yes" if fb['Would_Recommend'] == 'Yes' else "❌ No"
                st.markdown(f"**Would Recommend:** {recommend}")
        else:
            st.info("No customer feedback available for this order")
        
        # Recommendations
        st.subheader("💡 Order-Specific Recommendations")
        
        if order['Profit_Margin_%'] < 0:
            st.error(f"""
            🚨 **Loss-Making Order**
            - This order lost ₹{abs(order['True_Profit']):,.2f}
            - Recommendation: Increase pricing by at least {abs(order['Profit_Margin_%']) + 15:.0f}%
            """)
        elif order['Risk_Category'] == 'High_Risk':
            st.warning("""
            ⚠️ **High-Risk Order**
            - Proactive monitoring recommended
            - Consider assigning premium carrier
            - Set up automated customer notifications
            """)
        else:
            st.success("""
            ✅ **Well-Performing Order**
            - Continue current strategy
            - Replicate this model for similar orders
            """)

# Run the application
if __name__ == "__main__":
    main()