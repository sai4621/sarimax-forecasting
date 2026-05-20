# Subscriber.py (InfluxDB Version - LIDAR Only)
import json
import paho.mqtt.client as mqtt
import argparse
import sys
from time import sleep
from influxdb_client import InfluxDBClient, Point, WriteOptions
from influxdb_client.client.write_api import SYNCHRONOUS

# Broker settings
BROKER = "192.168.1.110"
PORT = 1884
TOPIC_LIDAR = "lidar/data"

# InfluxDB Configuration
INFLUX_CONFIG = {
    "url": "http://localhost:8086",
    "token": "uWH7SJYyP5I6Tktf1N2QPr0FKc3LQu9FXk7yBOjiBgSoWcK7kdBVihzj4oYWnnwYgyI_QPo0xTUcCSa-wszkqQ==",
    "org": "LOADS-DAMS",
    "bucket": "HDB-Points"
}

def init_influxdb():
    try:
        client = InfluxDBClient(
            url=INFLUX_CONFIG['url'],
            token=INFLUX_CONFIG['token'],
            org=INFLUX_CONFIG['org']
        )
        # Verify connection
        health = client.ping()
        print(f"InfluxDB connection successful. Version: {health.version}")
        return client
    except Exception as e:
        print(f"InfluxDB connection failed: {str(e)}")
        return None

def on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        print("Subscriber connected to broker.")
        client.subscribe(TOPIC_LIDAR)
        print(f"Subscribed to topic '{TOPIC_LIDAR}'")
    else:
        print(f"Failed to connect, return code {rc}")

def process_lidar_data(payload, write_api):
    try:
        data = json.loads(payload.decode())
        timestamp = data.get('timestamp')
        distances = data.get("distances", [])
        
        print("\nReceived LIDAR data:")
        print(f"Timestamp: {timestamp}")
        print(f"Sample distances (first 5): {distances[:5]}")

        # Create InfluxDB data point
        point = Point("lidar_scan") \
            .tag("sensor_type", "lidar") \
            .field("distance_count", len(distances)) \
            .time(timestamp)
        
        # Add individual distance measurements
        for idx, distance in enumerate(distances[:36]):  # Store first 36 points
            point.field(f"distance_{idx}", float(distance))
        
        write_api.write(
            bucket=INFLUX_CONFIG['bucket'],
            record=point
        )
        print("Data written to InfluxDB")

    except Exception as e:
        print(f"Error processing LIDAR data: {str(e)}")

def on_message(client, userdata, msg):
    if msg.topic == TOPIC_LIDAR:
        process_lidar_data(msg.payload, userdata['write_api'])

def connect_with_retry(client, broker, port, max_retries=5, retry_interval=3):
    retries = 0
    while retries < max_retries:
        try:
            client.connect(broker, port)
            return True
        except Exception as e:
            retries += 1
            print(f"Connection failed ({retries}/{max_retries}): {e}")
            sleep(retry_interval)
    return False

def parse_arguments():
    parser = argparse.ArgumentParser(description='MQTT subscriber for LIDAR data')
    parser.add_argument('--broker', type=str, default=BROKER,
                        help=f'MQTT broker address (default: {BROKER})')
    parser.add_argument('--port', type=int, default=PORT,
                        help=f'MQTT broker port (default: {PORT})')
    parser.add_argument('--lidar-topic', type=str, default=TOPIC_LIDAR,
                        help=f'MQTT topic for LIDAR data (default: {TOPIC_LIDAR})')
    return parser.parse_args()

def main():
    args = parse_arguments()
    
    print(f"Connecting to MQTT broker at {args.broker}:{args.port}")
    print(f"LIDAR topic: {args.lidar_topic}")

    # Initialize InfluxDB
    influx_client = init_influxdb()
    if not influx_client:
        sys.exit(1)
        
    write_api = influx_client.write_api(write_options=SYNCHRONOUS)

    # Create MQTT client
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="LidarSubscriber")
    client.user_data_set({"write_api": write_api})
    client.on_connect = on_connect
    client.on_message = on_message

    # Connection handling
    if not connect_with_retry(client, args.broker, args.port):
        print("Failed to connect to MQTT broker. Exiting.")
        influx_client.close()
        sys.exit(1)

    try:
        print("Waiting for LIDAR data...")
        client.loop_forever()
    except KeyboardInterrupt:
        print("\nSubscriber stopped by user")
    finally:
        influx_client.close()
        print("InfluxDB connection closed")

if __name__ == "__main__":
    main()