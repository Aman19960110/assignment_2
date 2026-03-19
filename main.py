import glob
import os
from datetime import time
import pandas as pd
from strategy import Config, Position, StraddleStrategy, Backtester


path_list = glob.glob(r"data/nifty*.parquet")


all_trades = []
config = Config()

for f in path_list:
    print(f'processing ... {f}')
    df = pd.read_parquet(f).sort_values("datetime")

    backtester = Backtester(config,df)
    trades = backtester.run()

    all_trades.append(trades)

print(pd.concat(all_trades))