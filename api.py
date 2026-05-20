from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from influxdb_client import InfluxDBClient
import pandas as pd

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

INFLUX_CONFIG = {
    "url": "http://localhost:8086",
    "token": "uWH7SJYyP5I6Tktf1N2QPr0FKc3LQu9FXk7yBOjiBgSoWcK7kdBVihzj4oYWnnwYgyI_QPo0xTUcCSa-wszkqQ==",
    "org": "LOADS-DAMS",
    "bucket": "HDB-Points"
}

def query_data(measurement, duration):
    client = InfluxDBClient(**INFLUX_CONFIG)
    query_api = client.query_api()
    
    flux_query = f'''
    from(bucket: "{INFLUX_CONFIG['bucket']}")
      |> range(start: -{duration})
      |> filter(fn: (r) => r._measurement == "{measurement}")
      |> pivot(rowKey: ["_time"], columnKey: ["_field"], valueColumn: "_value")
    '''
    
    result = query_api.query_data_frame(flux_query)
    client.close()
    
    if not result.empty:
        return result[['_time', 'prediction', 'lower_bound', 'upper_bound']] \
            .rename(columns={'_time': 'timestamp'}) \
            .to_dict(orient='records')
    return []

@app.get("/historical")
async def get_historical(hours: int = 24):
    client = InfluxDBClient(**INFLUX_CONFIG)
    query_api = client.query_api()
    
    flux_query = f'''
    from(bucket: "{INFLUX_CONFIG['bucket']}")
      |> range(start: -{hours}h)
      |> filter(fn: (r) => r._measurement == "sensor_data")
      |> aggregateWindow(every: 5m, fn: mean)
    '''
    
    result = query_api.query_data_frame(flux_query)
    client.close()
    
    if not result.empty:
        return result[['_time', '_value']] \
            .rename(columns={'_time': 'timestamp', '_value': 'value'}) \
            .to_dict(orient='records')
    return []

@app.get("/forecast")
async def get_forecast():
    return query_data("predictions", "24h")

@app.get("/confidence-interval")
async def get_confidence():
    return query_data("predictions", "24h")