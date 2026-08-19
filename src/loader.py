import pandas as pd
def load_data(path):
    df=pd.read_csv(path,encoding='utf-16')
    df['datetime']=pd.to_datetime(df['datetime'])
    return df.sort_values('datetime').reset_index(drop=True)
