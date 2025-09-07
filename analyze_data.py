import pandas as pd

# Read the CSV and check the data
df = pd.read_csv('data/datasets/LaDe-D processed/jilin_processed.csv')
print(f'Total rows in CSV: {len(df)}')
print(f'Columns: {list(df.columns)}')

# Check for missing required columns
required_columns = ['order_id', 'lng', 'lat']
for col in required_columns:
    missing = df[col].isna().sum()
    print(f'Missing {col}: {missing}')

# Check for duplicates
duplicates = df['order_id'].duplicated().sum()
print(f'Duplicate order_ids: {duplicates}')

# Check coordinate ranges
invalid_lat = ((df['lat'] < -90) | (df['lat'] > 90)).sum()
invalid_lng = ((df['lng'] < -180) | (df['lng'] > 180)).sum()
print(f'Invalid lat coordinates: {invalid_lat}')
print(f'Invalid lng coordinates: {invalid_lng}')

# Check for rows with any issues
clean_df = df.copy()
initial_count = len(clean_df)

# Step by step cleaning
clean_df = clean_df.drop_duplicates(subset=['order_id'], keep='first')
print(f'After removing duplicates: {len(clean_df)} (removed {initial_count - len(clean_df)})')

clean_df = clean_df.dropna(subset=required_columns)
print(f'After removing null values: {len(clean_df)} (removed {len(df) - len(clean_df)})')

clean_df = clean_df[
    (clean_df['lat'] >= -90) & (clean_df['lat'] <= 90) &
    (clean_df['lng'] >= -180) & (clean_df['lng'] <= 180)
]
print(f'After coordinate validation: {len(clean_df)} (removed {len(df) - len(clean_df)})')

print(f'Final records after cleaning: {len(clean_df)}')
print(f'Total records removed: {len(df) - len(clean_df)}')
