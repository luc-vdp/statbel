import os
import tempfile
from pathlib import Path

from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient
import plotly.graph_objects as go
import pyarrow.parquet as pq
from dash import Dash, Input, Output, dcc, html
from pyproj import Transformer


DATA_PATH = Path(
    os.environ.get(
        "STATBEL_DATA_PATH",
        Path(__file__).parent / "data" / "OPENDATA_MAP_2017-2024.parquet",
    )
)
DATA_CACHE_PATH = Path(tempfile.gettempdir()) / "statbel" / "accidents.parquet"
BELGIAN_BOUNDS = (2.4, 6.5, 49.4, 51.6)
CLASS_COLORS = {
    "met lichtgewonden": "#277da1",
    "met zwaargewonden": "#f9a826",
    "Met doden": "#d1495b",
    "dodelijk gewonden": "#772e25",
}


def resolve_data_path() -> Path:
    configured_path = os.environ.get("STATBEL_DATA_PATH")
    if configured_path:
        path = Path(configured_path)
        if not path.is_file():
            raise FileNotFoundError(f"Accident dataset not found at {path}.")
        return path
    if DATA_PATH.is_file():
        return DATA_PATH

    account_url = os.environ.get("STATBEL_STORAGE_ACCOUNT_URL")
    container_name = os.environ.get("STATBEL_BLOB_CONTAINER")
    blob_name = os.environ.get("STATBEL_BLOB_NAME")
    if not all((account_url, container_name, blob_name)):
        raise FileNotFoundError(
            f"Accident dataset not found at {DATA_PATH}. For Azure Blob Storage, "
            "set STATBEL_STORAGE_ACCOUNT_URL, STATBEL_BLOB_CONTAINER, and "
            "STATBEL_BLOB_NAME."
        )
    if DATA_CACHE_PATH.is_file():
        return DATA_CACHE_PATH

    DATA_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=DATA_CACHE_PATH.parent,
        prefix="accidents-",
        suffix=".parquet",
        delete=False,
    ) as temporary_file:
        temporary_path = Path(temporary_file.name)

    credential = DefaultAzureCredential()
    try:
        with BlobServiceClient(
            account_url=account_url, credential=credential
        ) as service:
            blob = service.get_blob_client(
                container=container_name,
                blob=blob_name,
            )
            with temporary_path.open("wb") as output:
                blob.download_blob().readinto(output)
        temporary_path.replace(DATA_CACHE_PATH)
    finally:
        credential.close()
        temporary_path.unlink(missing_ok=True)

    return DATA_CACHE_PATH


def load_accidents(path: Path) -> list[dict]:
    if not path.is_file():
        raise FileNotFoundError(
            f"Accident dataset not found at {path}. Set STATBEL_DATA_PATH "
            "to the Parquet file location."
        )

    table = pq.read_table(
        path,
        columns=[
            "DT_YEAR_COLLISION",
            "MS_X_COORD",
            "MS_Y_COORD",
            "TX_MUNTY_COLLISION_NL",
            "TX_CLASS_ACCIDENTS_NL",
        ],
    )
    rows = zip(
        table["DT_YEAR_COLLISION"].to_pylist(),
        table["MS_X_COORD"].to_pylist(),
        table["MS_Y_COORD"].to_pylist(),
        table["TX_MUNTY_COLLISION_NL"].to_pylist(),
        table["TX_CLASS_ACCIDENTS_NL"].to_pylist(),
    )

    valid_rows = [
        (year, x, y, municipality, accident_class)
        for year, x, y, municipality, accident_class in rows
        if year is not None
        and x is not None
        and y is not None
        and 20_000 < x < 300_000
        and 20_000 < y < 250_000
    ]
    transformer = Transformer.from_crs("EPSG:31370", "EPSG:4326", always_xy=True)
    longitudes, latitudes = transformer.transform(
        [row[1] for row in valid_rows],
        [row[2] for row in valid_rows],
    )
    west, east, south, north = BELGIAN_BOUNDS

    return [
        {
            "year": row[0],
            "longitude": longitude,
            "latitude": latitude,
            "municipality": row[3] or "Onbekende gemeente",
            "class": row[4] or "Onbekend",
        }
        for row, longitude, latitude in zip(valid_rows, longitudes, latitudes)
        if west <= longitude <= east and south <= latitude <= north
    ]


ACCIDENTS = load_accidents(resolve_data_path())
YEARS = sorted({accident["year"] for accident in ACCIDENTS})


def make_map(selected_year: int | str) -> go.Figure:
    accidents = [
        accident
        for accident in ACCIDENTS
        if selected_year == "all" or accident["year"] == selected_year
    ]
    figure = go.Figure()

    accident_classes = list(CLASS_COLORS)
    accident_classes.extend(
        sorted(
            {
                accident["class"]
                for accident in accidents
                if accident["class"] not in CLASS_COLORS
            }
        )
    )
    for accident_class in accident_classes:
        points = [
            accident
            for accident in accidents
            if accident["class"] == accident_class
        ]
        if not points:
            continue
        figure.add_trace(
            go.Scattermap(
                lon=[point["longitude"] for point in points],
                lat=[point["latitude"] for point in points],
                mode="markers",
                name=accident_class.capitalize(),
                marker={
                    "size": 6,
                    "color": CLASS_COLORS.get(accident_class, "#758195"),
                    "opacity": 0.55,
                },
                customdata=[
                    [point["municipality"], point["year"]] for point in points
                ],
                hovertemplate=(
                    "<b>%{customdata[0]}</b><br>"
                    "Jaar: %{customdata[1]}<br>"
                    f"Ernst: {accident_class.capitalize()}"
                    "<extra></extra>"
                ),
            )
        )

    figure.update_layout(
        map={
            "style": "carto-positron",
            "center": {"lat": 50.5, "lon": 4.7},
            "zoom": 7,
        },
        autosize=True,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        legend={
            "title": {"text": "Ernst"},
            "orientation": "h",
            "yanchor": "bottom",
            "y": 0.01,
            "xanchor": "left",
            "x": 0.02,
            "bgcolor": "rgba(255,255,255,0.9)",
        },
        paper_bgcolor="#ffffff",
        font={"family": "Inter, Segoe UI, sans-serif", "color": "#25344a"},
    )
    return figure


app = Dash(__name__, title="Verkeersongevallen in België")
server = app.server

app.layout = html.Main(
    className="page",
    children=[
        html.Header(
            className="page-header",
            children=[
                html.Div(
                    className="heading",
                    children=[
                        html.P("STATBEL · OPEN DATA", className="eyebrow"),
                        html.H1("Verkeersongevallen in België"),
                        html.P(
                            "Geolocaties van verkeersongevallen, 2017–2024",
                            className="subtitle",
                        ),
                    ],
                ),
                html.Div(
                    className="controls",
                    children=[
                        html.Label("Jaar", htmlFor="year-selector"),
                        dcc.Dropdown(
                            id="year-selector",
                            options=[
                                {"label": "Alle jaren", "value": "all"},
                                *[
                                    {"label": str(year), "value": year}
                                    for year in YEARS
                                ],
                            ],
                            value=max(YEARS),
                            clearable=False,
                            searchable=False,
                        ),
                    ],
                ),
            ],
        ),
        html.Section(
            className="map-card",
            children=[
                html.Div(
                    className="map-caption",
                    children=[
                        html.Strong(id="accident-count"),
                        html.Span(
                            "Ongevallen met een geldige locatie in België"
                        ),
                    ],
                ),
                dcc.Graph(
                    id="accident-map",
                    figure=make_map(max(YEARS)),
                    config={"displayModeBar": False, "scrollZoom": True},
                    className="map",
                ),
            ],
        ),
        html.Footer(
            className="footer",
            children=[
                html.Span(
                    [
                        "Bron: ",
                        html.A(
                            "Statbel — geolocalisatie verkeersongevallen",
                            href=(
                                "https://statbel.fgov.be/nl/open-data/"
                                "geolocalisatie-van-de-verkeersongevallen-2017-2024"
                            ),
                            target="_blank",
                            rel="noreferrer",
                        ),
                    ]
                ),
                html.Span("Coördinaten: Belgian Lambert 72 (EPSG:31370)"),
                html.Span(
                    [
                        "Kaart: © ",
                        html.A(
                            "OpenStreetMap-bijdragers",
                            href="https://www.openstreetmap.org/copyright",
                            target="_blank",
                            rel="noreferrer",
                        ),
                        " · © ",
                        html.A(
                            "CARTO",
                            href="https://carto.com/attributions",
                            target="_blank",
                            rel="noreferrer",
                        ),
                    ]
                ),
            ],
        ),
    ],
)


@app.callback(
    Output("accident-map", "figure"),
    Output("accident-count", "children"),
    Input("year-selector", "value"),
)
def update_map(selected_year: int | str) -> tuple[go.Figure, str]:
    count = sum(
        selected_year == "all" or accident["year"] == selected_year
        for accident in ACCIDENTS
    )
    return make_map(selected_year), f"{count:,}".replace(",", " ") + " punten"


if __name__ == "__main__":
    app.run(debug=os.environ.get("DASH_DEBUG") == "1")
