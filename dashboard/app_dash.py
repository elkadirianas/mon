import dash
from dash import dcc, html, Input, Output, State, callback_context
import dash_bootstrap_components as dbc
import plotly.graph_objs as go
import plotly.express as px
import pandas as pd
import requests
from datetime import datetime, timedelta
import logging
from typing import Dict, List, Any
import os

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
FASTAPI_URL = os.getenv('FASTAPI_URL', 'http://localhost:8000')
REFRESH_INTERVAL = 30  # seconds

class DashboardAPI:
    """API client for FastAPI backend."""
    
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.token = None
        self.headers = {}
    
    def login(self, username: str, password: str) -> bool:
        """Login and get JWT token."""
        try:
            response = requests.post(
                f"{self.base_url}/auth/login",
                json={"username": username, "password": password}
            )
            if response.status_code == 200:
                data = response.json()
                self.token = data['access_token']
                self.headers = {'Authorization': f'Bearer {self.token}'}
                logger.info("Successfully authenticated with FastAPI")
                return True
        except Exception as e:
            logger.error(f"Login failed: {str(e)}")
        return False
    
    def get_dashboard_overview(self) -> Dict[str, Any]:
        """Get dashboard overview data."""
        try:
            response = requests.get(
                f"{self.base_url}/api/monitoring/dashboard/overview",
                headers=self.headers
            )
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            logger.error(f"Failed to get dashboard overview: {str(e)}")
        return {}
    
    def get_interfaces_status(self) -> List[Dict[str, Any]]:
        """Get all interfaces status."""
        try:
            response = requests.get(
                f"{self.base_url}/api/monitoring/interfaces/status",
                headers=self.headers
            )
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            logger.error(f"Failed to get interfaces status: {str(e)}")
        return []
    
    def get_interface_kpis(self, interface_name: str) -> Dict[str, Any]:
        """Get KPIs for specific interface."""
        try:
            response = requests.get(
                f"{self.base_url}/api/monitoring/interfaces/{interface_name}/kpis",
                headers=self.headers
            )
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            logger.error(f"Failed to get KPIs for {interface_name}: {str(e)}")
        return {}
    
    def get_realtime_metrics(self, interface_name: str, hours: int = 1) -> List[Dict[str, Any]]:
        """Get real-time metrics for interface."""
        try:
            response = requests.get(
                f"{self.base_url}/api/monitoring/interfaces/{interface_name}/realtime",
                params={"hours": hours},
                headers=self.headers
            )
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            logger.error(f"Failed to get realtime metrics for {interface_name}: {str(e)}")
        return []
    
    def get_transaction_summaries(self, interface_name: str, period: str = "5min", days: int = 1) -> List[Dict[str, Any]]:
        """Get transaction summaries."""
        try:
            response = requests.get(
                f"{self.base_url}/api/monitoring/interfaces/{interface_name}/summaries",
                params={"period": period, "days": days},
                headers=self.headers
            )
            if response.status_code == 200:
                return response.json()
        except Exception as e:
            logger.error(f"Failed to get summaries for {interface_name}: {str(e)}")
        return []

# Initialize API client
api_client = DashboardAPI(FASTAPI_URL)

# Initialize Dash app
app = dash.Dash(
    __name__,
    external_stylesheets=[
        dbc.themes.BOOTSTRAP,
        dbc.icons.FONT_AWESOME,
        "https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap"
    ],
    suppress_callback_exceptions=True,
    title="Monetique Monitoring Dashboard"
)

# Custom CSS
app.index_string = '''
<!DOCTYPE html>
<html>
    <head>
        {%metas%}
        <title>{%title%}</title>
        {%favicon%}
        {%css%}
        <style>
            body {
                font-family: 'Inter', sans-serif;
                margin: 0;
                background-color: #f8f9fa;
            }
            .main-header {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                padding: 1rem 2rem;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }
            .kpi-card {
                background: white;
                border-radius: 8px;
                padding: 1.5rem;
                box-shadow: 0 2px 4px rgba(0,0,0,0.05);
                border-left: 4px solid #667eea;
                margin-bottom: 1rem;
            }
            .status-online { border-left-color: #28a745; }
            .status-degraded { border-left-color: #ffc107; }
            .status-offline { border-left-color: #dc3545; }
            .metric-value {
                font-size: 2rem;
                font-weight: 600;
                margin-bottom: 0.5rem;
            }
            .metric-label {
                color: #6c757d;
                font-size: 0.875rem;
                text-transform: uppercase;
                letter-spacing: 0.5px;
            }
            .interface-card {
                background: white;
                border-radius: 8px;
                padding: 1rem;
                margin-bottom: 1rem;
                box-shadow: 0 2px 4px rgba(0,0,0,0.05);
            }
            .status-badge {
                padding: 0.25rem 0.75rem;
                border-radius: 20px;
                font-size: 0.75rem;
                font-weight: 500;
                text-transform: uppercase;
            }
            .status-badge.online {
                background-color: #d4edda;
                color: #155724;
            }
            .status-badge.degraded {
                background-color: #fff3cd;
                color: #856404;
            }
            .status-badge.offline {
                background-color: #f8d7da;
                color: #721c24;
            }
        </style>
    </head>
    <body>
        {%app_entry%}
        <footer>
            {%config%}
            {%scripts%}
            {%renderer%}
        </footer>
    </body>
</html>
'''

def create_login_layout():
    """Create login page layout."""
    return dbc.Container([
        dbc.Row([
            dbc.Col([
                dbc.Card([
                    dbc.CardHeader([
                        html.H3("Monetique Monitoring", className="text-center mb-0"),
                        html.P("Payment Systems Dashboard", className="text-center text-muted mb-0")
                    ]),
                    dbc.CardBody([
                        dbc.Form([
                            dbc.Row([
                                dbc.Label("Username", html_for="login-username"),
                                dbc.Input(
                                    id="login-username",
                                    type="text",
                                    placeholder="Enter username",
                                    value="admin"
                                ),
                            ], className="mb-3"),
                            dbc.Row([
                                dbc.Label("Password", html_for="login-password"),
                                dbc.Input(
                                    id="login-password",
                                    type="password",
                                    placeholder="Enter password",
                                    value="admin123"
                                ),
                            ], className="mb-3"),
                            dbc.Button(
                                "Login",
                                id="login-button",
                                color="primary",
                                className="w-100",
                                size="lg"
                            ),
                            html.Div(id="login-alert", className="mt-3")
                        ])
                    ])
                ], style={"maxWidth": "400px"})
            ], width=12, className="d-flex justify-content-center align-items-center min-vh-100")
        ])
    ], fluid=True)

def create_main_layout():
    """Create main dashboard layout."""
    return html.Div([
        # Header
        html.Div([
            dbc.Container([
                dbc.Row([
                    dbc.Col([
                        html.H1("Monetique Monitoring Dashboard", className="mb-0"),
                        html.P("Real-time Payment Systems Monitoring", className="mb-0 opacity-75")
                    ], width=8),
                    dbc.Col([
                        html.Div([
                            html.Span(id="last-updated", className="me-3"),
                            dbc.Button(
                                [html.I(className="fas fa-sync-alt me-2"), "Refresh"],
                                id="refresh-button",
                                color="light",
                                outline=True,
                                size="sm"
                            )
                        ], className="text-end")
                    ], width=4)
                ])
            ], fluid=True)
        ], className="main-header"),
        
        # Main content
        dbc.Container([
            # Overview KPIs
            dbc.Row([
                dbc.Col([
                    html.H4("System Overview", className="mb-3 mt-4"),
                    html.Div(id="overview-kpis")
                ], width=12)
            ]),
            
            # Interface Status Cards
            dbc.Row([
                dbc.Col([
                    html.H4("Interface Status", className="mb-3 mt-4"),
                    html.Div(id="interface-cards")
                ], width=12)
            ]),
            
            # Charts Section
            dbc.Row([
                dbc.Col([
                    html.H4("Real-time Metrics", className="mb-3 mt-4"),
                    dbc.Tabs([
                        dbc.Tab(label="Transaction Volume", tab_id="volume-tab"),
                        dbc.Tab(label="Success Rates", tab_id="success-tab"),
                        dbc.Tab(label="Response Times", tab_id="response-tab"),
                        dbc.Tab(label="Historical Trends", tab_id="historical-tab")
                    ], id="chart-tabs", active_tab="volume-tab"),
                    html.Div(id="chart-content", className="mt-3")
                ], width=12)
            ])
        ], fluid=True, className="py-4"),
        
        # Auto-refresh interval
        dcc.Interval(
            id='interval-component',
            interval=REFRESH_INTERVAL * 1000,  # in milliseconds
            n_intervals=0
        ),
        
        # Store for authentication state
        dcc.Store(id='auth-state', data={'authenticated': False}),
        dcc.Store(id='dashboard-data', data={})
    ])

# App layout with conditional rendering
app.layout = html.Div([
    dcc.Location(id='url', refresh=False),
    html.Div(id='page-content')
])

@app.callback(
    Output('page-content', 'children'),
    Input('auth-state', 'data')
)
def display_page(auth_data):
    """Display login or main page based on authentication."""
    if auth_data and auth_data.get('authenticated'):
        return create_main_layout()
    return create_login_layout()

@app.callback(
    [Output('auth-state', 'data'),
     Output('login-alert', 'children')],
    Input('login-button', 'n_clicks'),
    [State('login-username', 'value'),
     State('login-password', 'value')]
)
def handle_login(n_clicks, username, password):
    """Handle login authentication."""
    if n_clicks and username and password:
        if api_client.login(username, password):
            return {'authenticated': True}, dbc.Alert(
                "Login successful!", color="success", dismissable=True
            )
        else:
            return {'authenticated': False}, dbc.Alert(
                "Invalid credentials. Please try again.", color="danger", dismissable=True
            )
    return {'authenticated': False}, ""

@app.callback(
    [Output('dashboard-data', 'data'),
     Output('last-updated', 'children')],
    [Input('interval-component', 'n_intervals'),
     Input('refresh-button', 'n_clicks')],
    State('auth-state', 'data')
)
def update_dashboard_data(n_intervals, refresh_clicks, auth_data):
    """Update dashboard data from API."""
    if not auth_data or not auth_data.get('authenticated'):
        return {}, ""
    
    try:
        # Get overview data
        overview = api_client.get_dashboard_overview()
        interfaces = api_client.get_interfaces_status()
        
        # Get detailed data for each interface
        interface_details = {}
        for interface in interfaces:
            name = interface['interface_name']
            kpis = api_client.get_interface_kpis(name)
            realtime = api_client.get_realtime_metrics(name, hours=2)
            summaries = api_client.get_transaction_summaries(name, period="5min", days=1)
            
            interface_details[name] = {
                'kpis': kpis,
                'realtime': realtime,
                'summaries': summaries
            }
        
        dashboard_data = {
            'overview': overview,
            'interfaces': interfaces,
            'interface_details': interface_details,
            'last_updated': datetime.now().isoformat()
        }
        
        last_updated = f"Last updated: {datetime.now().strftime('%H:%M:%S')}"
        
        return dashboard_data, last_updated
        
    except Exception as e:
        logger.error(f"Failed to update dashboard data: {str(e)}")
        return {}, f"Error updating data: {str(e)}"

@app.callback(
    Output('overview-kpis', 'children'),
    Input('dashboard-data', 'data')
)
def update_overview_kpis(dashboard_data):
    """Update overview KPI cards."""
    if not dashboard_data or 'overview' not in dashboard_data:
        return html.Div("Loading overview data...", className="text-center p-4")
    
    overview = dashboard_data['overview']
    
    return dbc.Row([
        dbc.Col([
            html.Div([
                html.Div(f"{overview.get('total_interfaces', 0)}", className="metric-value"),
                html.Div("Total Interfaces", className="metric-label")
            ], className="kpi-card")
        ], width=2),
        dbc.Col([
            html.Div([
                html.Div(f"{overview.get('interfaces_online', 0)}", className="metric-value text-success"),
                html.Div("Online", className="metric-label")
            ], className="kpi-card status-online")
        ], width=2),
        dbc.Col([
            html.Div([
                html.Div(f"{overview.get('interfaces_degraded', 0)}", className="metric-value text-warning"),
                html.Div("Degraded", className="metric-label")
            ], className="kpi-card status-degraded")
        ], width=2),
        dbc.Col([
            html.Div([
                html.Div(f"{overview.get('total_transactions_today', 0):,}", className="metric-value"),
                html.Div("Transactions Today", className="metric-label")
            ], className="kpi-card")
        ], width=3),
        dbc.Col([
            html.Div([
                html.Div(f"{overview.get('overall_success_rate', 0):.1f}%", className="metric-value text-success"),
                html.Div("Success Rate", className="metric-label")
            ], className="kpi-card")
        ], width=3)
    ])

@app.callback(
    Output('interface-cards', 'children'),
    Input('dashboard-data', 'data')
)
def update_interface_cards(dashboard_data):
    """Update interface status cards."""
    if not dashboard_data or 'interfaces' not in dashboard_data:
        return html.Div("Loading interface data...", className="text-center p-4")
    
    interfaces = dashboard_data['interfaces']
    cards = []
    
    for interface in interfaces:
        status = interface['status'].lower()
        success_rate = interface.get('success_rate_today', 0)
        
        card = dbc.Col([
            html.Div([
                dbc.Row([
                    dbc.Col([
                        html.H5(interface['interface_name'], className="mb-1"),
                        html.Span(
                            interface['status'],
                            className=f"status-badge {status}"
                        )
                    ], width=6),
                    dbc.Col([
                        html.Div(f"{interface['total_transactions_today']:,}", className="h4 mb-0 text-end"),
                        html.Small("Transactions Today", className="text-muted")
                    ], width=6)
                ]),
                html.Hr(),
                dbc.Row([
                    dbc.Col([
                        html.Small("Success Rate", className="text-muted"),
                        html.Div(f"{success_rate:.1f}%", className="h6 mb-0")
                    ], width=4),
                    dbc.Col([
                        html.Small("Rejected Technical", className="text-muted"),
                        html.Div(f"{interface['rejected_technical_today']}", className="h6 mb-0")
                    ], width=4),
                    dbc.Col([
                        html.Small("Avg Response", className="text-muted"),
                        html.Div(f"{interface.get('avg_processing_time_ms', 0):.0f}ms", className="h6 mb-0")
                    ], width=4)
                ])
            ], className="interface-card")
        ], width=6, lg=3)
        
        cards.append(card)
    
    return dbc.Row(cards)

@app.callback(
    Output('chart-content', 'children'),
    [Input('chart-tabs', 'active_tab'),
     Input('dashboard-data', 'data')]
)
def update_charts(active_tab, dashboard_data):
    """Update charts based on selected tab."""
    if not dashboard_data or 'interface_details' not in dashboard_data:
        return html.Div("Loading chart data...", className="text-center p-4")
    
    if active_tab == "volume-tab":
        return create_volume_charts(dashboard_data)
    elif active_tab == "success-tab":
        return create_success_rate_charts(dashboard_data)
    elif active_tab == "response-tab":
        return create_response_time_charts(dashboard_data)
    elif active_tab == "historical-tab":
        return create_historical_charts(dashboard_data)
    
    return html.Div("Select a tab to view charts")

def create_volume_charts(dashboard_data):
    """Create transaction volume charts."""
    interface_details = dashboard_data['interface_details']
    
    # Real-time volume chart
    fig_realtime = go.Figure()
    
    for interface_name, details in interface_details.items():
        realtime_data = details.get('realtime', [])
        if realtime_data:
            df = pd.DataFrame(realtime_data)
            df['metric_timestamp'] = pd.to_datetime(df['metric_timestamp'])
            
            fig_realtime.add_trace(go.Scatter(
                x=df['metric_timestamp'],
                y=df['transactions_last_5min'],
                mode='lines+markers',
                name=f"{interface_name} (5min)",
                line=dict(width=2)
            ))
    
    fig_realtime.update_layout(
        title="Transaction Volume (Last 5 Minutes)",
        xaxis_title="Time",
        yaxis_title="Transactions",
        height=400,
        template="plotly_white"
    )
    
    return dcc.Graph(figure=fig_realtime)

def create_success_rate_charts(dashboard_data):
    """Create success rate charts."""
    interface_details = dashboard_data['interface_details']
    
    # Success rate comparison
    interfaces = []
    success_rates = []
    
    for interface_name, details in interface_details.items():
        kpis = details.get('kpis', {})
        interfaces.append(interface_name)
        success_rates.append(kpis.get('success_rate', 0))
    
    fig = go.Figure(data=[
        go.Bar(
            x=interfaces,
            y=success_rates,
            marker_color=['#28a745' if rate >= 95 else '#ffc107' if rate >= 80 else '#dc3545' for rate in success_rates]
        )
    ])
    
    fig.update_layout(
        title="Success Rate by Interface",
        xaxis_title="Interface",
        yaxis_title="Success Rate (%)",
        height=400,
        template="plotly_white"
    )
    
    return dcc.Graph(figure=fig)

def create_response_time_charts(dashboard_data):
    """Create response time charts."""
    interface_details = dashboard_data['interface_details']
    
    # Response time comparison
    interfaces = []
    response_times = []
    
    for interface_name, details in interface_details.items():
        kpis = details.get('kpis', {})
        interfaces.append(interface_name)
        response_times.append(kpis.get('avg_processing_time_ms', 0))
    
    fig = go.Figure(data=[
        go.Bar(
            x=interfaces,
            y=response_times,
            marker_color='#667eea'
        )
    ])
    
    fig.update_layout(
        title="Average Response Time by Interface",
        xaxis_title="Interface",
        yaxis_title="Response Time (ms)",
        height=400,
        template="plotly_white"
    )
    
    return dcc.Graph(figure=fig)

def create_historical_charts(dashboard_data):
    """Create historical trend charts."""
    interface_details = dashboard_data['interface_details']
    
    # Historical summaries chart
    fig = go.Figure()
    
    for interface_name, details in interface_details.items():
        summaries = details.get('summaries', [])
        if summaries:
            df = pd.DataFrame(summaries)
            df['period_start'] = pd.to_datetime(df['period_start'])
            df['success_rate'] = (df['successful_transactions'] / df['total_transactions'] * 100).fillna(0)
            
            fig.add_trace(go.Scatter(
                x=df['period_start'],
                y=df['success_rate'],
                mode='lines',
                name=f"{interface_name} Success Rate",
                line=dict(width=2)
            ))
    
    fig.update_layout(
        title="Historical Success Rate Trends (Last 24 Hours)",
        xaxis_title="Time",
        yaxis_title="Success Rate (%)",
        height=400,
        template="plotly_white"
    )
    
    return dcc.Graph(figure=fig)

if __name__ == '__main__':
    # Try to authenticate with default credentials for development
    if os.getenv('ENVIRONMENT', 'development') == 'development':
        api_client.login('admin', 'admin123')
    
    app.run_server(
        host='0.0.0.0',
        port=8050,
        debug=os.getenv('ENVIRONMENT', 'development') == 'development'
    )
