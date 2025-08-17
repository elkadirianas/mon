import dash_bootstrap_components as dbc
from dash import html, dcc

def create_navbar(title: str = "Monetique Monitoring") -> dbc.Navbar:
    """Create navigation bar."""
    
    return dbc.Navbar([
        dbc.Container([
            dbc.Row([
                dbc.Col([
                    html.A(
                        dbc.Row([
                            dbc.Col(html.I(className="fas fa-chart-line fa-lg")),
                            dbc.Col(dbc.NavbarBrand(title, className="ms-2"))
                        ], align="center", className="g-0"),
                        href="/",
                        style={"textDecoration": "none"}
                    )
                ], width="auto"),
                dbc.Col([
                    dbc.Nav([
                        dbc.NavItem(dbc.NavLink("Dashboard", href="/", active="exact")),
                        dbc.NavItem(dbc.NavLink("Reports", href="/reports")),
                        dbc.NavItem(dbc.NavLink("Alerts", href="/alerts")),
                        dbc.NavItem(dbc.NavLink("Settings", href="/settings"))
                    ], navbar=True)
                ], width="auto", className="ms-auto")
            ], className="w-100")
        ], fluid=True)
    ], color="primary", dark=True, className="mb-4")

def create_sidebar() -> html.Div:
    """Create sidebar navigation."""
    
    return html.Div([
        html.H4("Interfaces", className="sidebar-header"),
        dbc.Nav([
            dbc.NavLink("ATM", href="/interface/ATM", active="partial"),
            dbc.NavLink("VISA", href="/interface/VISA", active="partial"),
            dbc.NavLink("MDS", href="/interface/MDS", active="partial"),
            dbc.NavLink("CIS", href="/interface/CIS", active="partial")
        ], vertical=True, pills=True),
        
        html.Hr(),
        
        html.H4("Time Ranges", className="sidebar-header"),
        dbc.Nav([
            dbc.NavLink("Last Hour", href="?range=1h", active="partial"),
            dbc.NavLink("Last 24h", href="?range=24h", active="partial"),
            dbc.NavLink("Last Week", href="?range=7d", active="partial"),
            dbc.NavLink("Last Month", href="?range=30d", active="partial")
        ], vertical=True, pills=True)
    ], className="sidebar")

def create_loading_spinner(text: str = "Loading...") -> html.Div:
    """Create loading spinner component."""
    
    return html.Div([
        dbc.Spinner(
            html.Div(text, className="mt-3"),
            color="primary",
            type="border"
        )
    ], className="text-center p-4")

def create_error_alert(message: str) -> dbc.Alert:
    """Create error alert component."""
    
    return dbc.Alert([
        html.I(className="fas fa-exclamation-triangle me-2"),
        message
    ], color="danger", dismissable=True)

def create_info_card(title: str, content: str, icon: str = None, 
                    color: str = "primary") -> dbc.Card:
    """Create information card component."""
    
    card_header = [html.H5(title, className="mb-0")]
    if icon:
        card_header.insert(0, html.I(className=f"{icon} me-2"))
    
    return dbc.Card([
        dbc.CardHeader(card_header),
        dbc.CardBody([
            html.P(content, className="card-text")
        ])
    ], color=color, outline=True)
