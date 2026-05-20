import pandas as pd
from pmdarima import auto_arima
from datetime import timedelta

def main():
    # ======================
    # 1. Sample 9-5 Data (Replace with your actual data)
    # ======================
    # Last 3 days of data (9 AM to 5 PM hourly)
    data = {
        'timestamp': [
            # Yesterday
            '2024-01-14 09:00', '2024-01-14 10:00', '2024-01-14 11:00',
            '2024-01-14 12:00', '2024-01-14 13:00', '2024-01-14 14:00',
            '2024-01-14 15:00', '2024-01-14 16:00', '2024-01-14 17:00',
            
            # Day before yesterday
            '2024-01-13 09:00', '2024-01-13 10:00', '2024-01-13 11:00',
            '2024-01-13 12:00', '2024-01-13 13:00', '2024-01-13 14:00',
            '2024-01-13 15:00', '2024-01-13 16:00', '2024-01-13 17:00',
        ],
        'queue': [
            # Yesterday's values
            15, 22, 27, 35, 40, 38, 32, 25, 18,
            
            # Day before yesterday's values
            12, 20, 25, 32, 38, 35, 30, 22, 15
        ]
    }
    
    df = pd.DataFrame(data)
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df = df.set_index('timestamp').sort_index()
    
    # ======================
    # 2. Show Previous Day's Data
    # ======================
    last_date = df.index[-9:].date[0]  # Get last full day
    yesterday = df[df.index.date == last_date]
    
    print("Previous Day's Queue Data (9 AM - 5 PM):")
    print(yesterday.to_string(formatters={
        'queue': '{:.0f}'.format
    }, header=False))
    
    # ======================
    # 3. Train and Predict
    # ======================
    model = auto_arima(
        df['queue'],
        seasonal=False
    )
    
    # Generate next day's hours (9 AM to 5 PM)
    next_day_start = yesterday.index[-1] + timedelta(hours=16)
    prediction_hours = pd.date_range(
        start=next_day_start.replace(hour=9, minute=0),
        periods=9,
        freq='H'
    )
    
    forecast = model.predict(n_periods=9, return_conf_int=True)
    
    # ======================
    # 4. Display Predictions
    # ======================
    print("\nNext Day Predictions:")
    for hour, pred, (low, high) in zip(prediction_hours, forecast[0], forecast[1]):
        print(f"{hour.strftime('%H:%M'):>5}: {round(pred):>2} people "
              f"(95% CI: {round(low):>2}-{round(high):>2})")

if __name__ == "__main__":
    main()