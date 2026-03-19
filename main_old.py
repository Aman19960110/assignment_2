import glob
from datetime import time
import pandas as pd
from strategy import Config


config = Config()
result = []

path_list = glob.glob("data/nifty*.parquet")

for f in path_list:
    df = pd.read_parquet(f).sort_values("datetime")

    position = False

    for i, row in df.groupby('datetime'):
        if not position and i.time() >= config.start_time and i.time() < config.end_time:
            atm_strike = round(row['close_spot'].iloc[0]/50)*50
            ce_entry = row[(row['right'] == 'Call') & (row['strike_price'] == atm_strike)]['close_opt'].iloc[0]
            pe_entry = row[(row['right'] == 'Put') & (row['strike_price'] == atm_strike)]['close_opt'].iloc[0]
            entry_time  = i
            straddle_price = ce_entry + pe_entry
            position = True
            print(f"Datetime: {i} | , Underlying : {row['close_spot'].iloc[0]}  |, ATM Strike: {atm_strike} | Straddle Price: {straddle_price}")

        if position and i.time()>=time(15,15) :
            ce_exit = row[(row['right'] == 'Call') & (row['strike_price'] == atm_strike)]['close_opt'].iloc[0]
            pe_exit = row[(row['right'] == 'Put') & (row['strike_price'] == atm_strike)]['close_opt'].iloc[0]
            straddle_exit = ce_exit + pe_exit
            exit_time  = i
            result.append({
                'entry time': entry_time,
                'exit time': exit_time,
                'atm strike': atm_strike,
                'call entry': ce_entry,
                'put entry': pe_entry,
                'straddle': straddle_price,
                'call exit': ce_exit,
                'put exit': pe_exit,
                'straddle exit': straddle_exit,

            })

            position = False
            print(result)
        


        
    break
