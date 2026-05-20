# sarimax_predictor.py (InfluxDB Integrated)
import pandas as pd
import numpy as np
from influxdb_client import InfluxDBClient
from statsmodels.tsa.statespace.sarimax import SARIMAX
from pmdarima import auto_arima
import joblib
import logging
from datetime import datetime, timedelta

# Configuration
INFLUX_CONFIG = {
    "url": "http://localhost:8086",
    "token": "uWH7SJYyP5I6Tktf1N2QPr0FKc3LQu9FXk7yBOjiBgSoWcK7kdBVihzj4oYWnnwYgyI_QPo0xTUcCSa-wszkqQ==",
    "org": "LOADS-DAMS",
    "bucket": "HDB-Points"
}

MODEL_PATH = "sarimax_model.pkl"
TRAINING_DAYS = 7  # Use 7 days of historical data for training
PREDICTION_STEPS = 24  # Predict next 24 hours

def query_historical_data(days: int):
    """Query historical LIDAR data from InfluxDB"""
    try:
        client = InfluxDBClient(
            url=INFLUX_CONFIG['url'],
            token=INFLUX_CONFIG['token'],
            org=INFLUX_CONFIG['org']
        )
        
        query = f'''
        from(bucket: "{INFLUX_CONFIG['bucket']}")
          |> range(start: -{days}d)
          |> filter(fn: (r) => r._measurement == "lidar_scan")
          |> filter(fn: (r) => r._field == "distance_count")
          |> aggregateWindow(every: 1h, fn: mean)
        '''
        
        df = client.query_api().query_data_frame(query)
        client.close()
        
        if not df.empty:
            df['_time'] = pd.to_datetime(df['_time'])
            return df.set_index('_time')['_value'].rename('distance_count')
        return None
        
    except Exception as e:
        logging.error(f"Query error: {str(e)}")
        return None

def train_and_predict():
    """Main training and prediction workflow"""
    try:
        # 1. Get historical data
        ts = query_historical_data(TRAINING_DAYS)
        if ts is None or len(ts) < 24*TRAINING_DAYS/2:
            logging.warning("Insufficient training data")
            return None
            
        # 2. Preprocess data
        ts = ts.resample('H').mean().ffill()
        
        # 3. Automatic parameter selection
        auto_model = auto_arima(
            ts,
            seasonal=True,
            m=24,
            trace=True,
            suppress_warnings=True,
            error_action='ignore'
        )
        
        # 4. Train final model
        model = SARIMAX(
            ts,
            order=auto_model.order,
            seasonal_order=auto_model.seasonal_order
        )
        results = model.fit(disp=False)
        
        # 5. Generate predictions
        forecast = results.get_forecast(steps=PREDICTION_STEPS)
        preds = forecast.predicted_mean
        conf = forecast.conf_int()
        
        # 6. Prepare prediction data
        predictions = pd.DataFrame({
            'prediction': preds.values,
            'lower_bound': conf.iloc[:, 0],
            'upper_bound': conf.iloc[:, 1]
        }, index=pd.date_range(
            start=ts.index[-1] + timedelta(hours=1),
            periods=PREDICTION_STEPS,
            freq='H'
        ))
        
        # 7. Write predictions to InfluxDB
        client = InfluxDBClient(**INFLUX_CONFIG)
        write_api = client.write_api()
        
        for timestamp, row in predictions.iterrows():
            point = Point("predictions") \
                .tag("model", "sarimax") \
                .field("prediction", row['prediction']) \
                .field("lower_bound", row['lower_bound']) \
                .field("upper_bound", row['upper_bound']) \
                .time(timestamp)
                
            write_api.write(bucket=INFLUX_CONFIG['bucket'], record=point)
        
        client.close()
        
        # 8. Save updated model
        joblib.dump(results, MODEL_PATH)
        logging.info(f"Model updated. Predictions written to InfluxDB")
        
        return predictions
        
    except Exception as e:
        logging.error(f"Training failed: {str(e)}")
        return None

def main():
    """Main execution loop"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s'
    )
    
    # Run continuously with hourly updates
    while True:
        try:
            logging.info("Starting model update...")
            predictions = train_and_predict()
            
            if predictions is not None:
                logging.info(f"Next prediction: {predictions.iloc[0]['prediction']:.1f} "
                            f"({predictions.iloc[0]['lower_bound']:.1f}-"
                            f"{predictions.iloc[0]['upper_bound']:.1f})")
            
            # Sleep for 1 hour between updates
            time.sleep(3600)
            
        except KeyboardInterrupt:
            logging.info("Stopped by user")
            break

if __name__ == "__main__":
    main()