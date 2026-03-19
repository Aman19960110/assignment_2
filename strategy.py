import pandas as  pd
from datetime import time
class Config:
    start_time = time(9,20)
    end_time = time(15,15) 

    sl_on_straddle_entry = 0.1


class Position:
    def __init__(self,config):
        self.active = False
        self.config = config

    def get_atm_strike(self,row):
        return round(row['close_spot'].iloc[0]/50)*50

    def enter(self,timestamp,row):
        self.entry_time = timestamp
        self.atm_strike = self.get_atm_strike(row)
        
        self.ce_entry = row[(row['right'] == 'Call') & (row['strike_price'] == self.atm_strike)]['close_opt'].iloc[0]
        self.pe_entry = row[(row['right'] == 'Put') & (row['strike_price'] == self.atm_strike)]['close_opt'].iloc[0]

        self.straddle_price = self.ce_entry + self.pe_entry
        self.active = True

    def check_exit(self,timestamp,row):
        if not self.active:
            return None
        
        ce_exit = row[(row['right'] == 'Call') & (row['strike_price'] == self.atm_strike)]['close_opt'].iloc[0]
        pe_exit = row[(row['right'] == 'Put') & (row['strike_price'] == self.atm_strike)]['close_opt'].iloc[0]
        self.straddle_exit = ce_exit + pe_exit
        
        time_hit = timestamp.time() >= self.config.end_time
        sl_value = (self.straddle_price * self.config.sl_on_straddle_entry) + self.straddle_price
        sl = self.straddle_exit >  sl_value
        reason = ('time sl' if time_hit else
                  'straddle sl' if sl else
                  None
                  )
        if not time_hit or not sl:
            return None
        
        
        self.exit_time  = timestamp
        self.active = False
        return {
                'entry time': self.entry_time,
                'exit time': self.exit_time,
                'atm strike': self.atm_strike,
                'call entry': self.ce_entry,
                'put entry': self.pe_entry,
                'straddle': self.straddle_price,
                'call exit': ce_exit,
                'put exit': pe_exit,
                'straddle exit': self.straddle_exit,
                'reason' : reason

            }
        

class StraddleStrategy:
    def __init__(self,config):
        self.config = config

    
    def check_entry(self,timestamp):
        if timestamp.time() < self.config.start_time:
            return False
        if timestamp.time() >self.config.end_time:
            return False
        return True


class Backtester:
    def __init__(self,config,df):
        self.config = config
        self.df = df
        self.result = []

    def run(self):
        
        strategy = StraddleStrategy(self.config)
        position = Position(self.config)
        for i,row in self.df.groupby('datetime'):
            if not position.active and  strategy.check_entry(i):
                position.enter(i,row)

            trade = position.check_exit(i,row)

            if trade:
                self.result.append(trade)
                

                return pd.DataFrame(self.result)