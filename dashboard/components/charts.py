import plotly.graph_objs as go
import plotly.express as px
import pandas as pd
from typing import Dict, List, Any

def create_kpi_gauge(value: float, title: str, max_value: float = 100, 
                     color_ranges: List[Dict] = None) -> go.Figure:
    """Create a KPI gauge chart."""
    
    if color_ranges is None:
        color_ranges = [
            {"range": [0, 50], "color": "red"},
            {"range": [50, 80], "color": "yellow"},
            {"range": [80, 100], "color": "green"}
        ]
    
    fig = go.Figure(go.Indicator(
        mode="gauge+number+delta",
        value=value,
        domain={'x': [0, 1], 'y': [0, 1]},
        title={'text': title},
        gauge={
            'axis': {'range': [None, max_value]},
            'bar': {'color': "darkblue"},
            'steps': [
                {'range': [0, max_value * 0.5], 'color': "lightgray"},
                {'range': [max_value * 0.5, max_value * 0.8], 'color': "gray"}
            ],
            'threshold': {
                'line': {'color': "red", 'width': 4},
                'thickness': 0.75,
                'value': max_value * 0.9
            }
        }
    ))
    
    fig.update_layout(height=300, margin=dict(l=20, r=20, t=40, b=20))
    return fig

def create_time_series_chart(data: List[Dict], x_field: str, y_field: str, 
                           title: str, color_field: str = None) -> go.Figure:
    """Create a time series chart."""
    
    df = pd.DataFrame(data)
    if df.empty:
        return go.Figure().add_annotation(
            text="No data available",
            xref="paper", yref="paper",
            x=0.5, y=0.5, showarrow=False
        )
    
    df[x_field] = pd.to_datetime(df[x_field])
    
    if color_field:
        fig = px.line(df, x=x_field, y=y_field, color=color_field, title=title)
    else:
        fig = px.line(df, x=x_field, y=y_field, title=title)
    
    fig.update_layout(
        height=400,
        template="plotly_white",
        xaxis_title="Time",
        yaxis_title=y_field.replace('_', ' ').title()
    )
    
    return fig

def create_status_pie_chart(status_data: Dict[str, int], title: str) -> go.Figure:
    """Create a pie chart for status distribution."""
    
    labels = list(status_data.keys())
    values = list(status_data.values())
    
    colors = {
        'ONLINE': '#28a745',
        'DEGRADED': '#ffc107', 
        'OFFLINE': '#dc3545',
        'SUCCESS': '#28a745',
        'REJECTED_TECHNICAL': '#ffc107',
        'REJECTED_FUNCTIONAL': '#dc3545'
    }
    
    fig = go.Figure(data=[go.Pie(
        labels=labels,
        values=values,
        marker_colors=[colors.get(label, '#6c757d') for label in labels],
        textinfo='label+percent',
        textposition='inside'
    )])
    
    fig.update_layout(
        title=title,
        height=300,
        margin=dict(l=20, r=20, t=40, b=20)
    )
    
    return fig

def create_heatmap(data: List[Dict], x_field: str, y_field: str, 
                   z_field: str, title: str) -> go.Figure:
    """Create a heatmap chart."""
    
    df = pd.DataFrame(data)
    if df.empty:
        return go.Figure().add_annotation(
            text="No data available",
            xref="paper", yref="paper",
            x=0.5, y=0.5, showarrow=False
        )
    
    # Pivot data for heatmap
    pivot_df = df.pivot_table(
        values=z_field,
        index=y_field,
        columns=x_field,
        aggfunc='mean'
    )
    
    fig = go.Figure(data=go.Heatmap(
        z=pivot_df.values,
        x=pivot_df.columns,
        y=pivot_df.index,
        colorscale='RdYlGn',
        reversescale=True
    ))
    
    fig.update_layout(
        title=title,
        height=400,
        template="plotly_white"
    )
    
    return fig

def create_comparison_bar_chart(data: Dict[str, float], title: str, 
                               color_threshold: float = None) -> go.Figure:
    """Create a comparison bar chart."""
    
    interfaces = list(data.keys())
    values = list(data.values())
    
    # Color bars based on threshold
    if color_threshold:
        colors = ['#28a745' if v >= color_threshold else '#dc3545' for v in values]
    else:
        colors = '#667eea'
    
    fig = go.Figure(data=[go.Bar(
        x=interfaces,
        y=values,
        marker_color=colors,
        text=[f"{v:.1f}" for v in values],
        textposition='auto'
    )])
    
    fig.update_layout(
        title=title,
        height=400,
        template="plotly_white",
        xaxis_title="Interface",
        yaxis_title="Value"
    )
    
    return fig
