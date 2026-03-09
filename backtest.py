import glob
file_path = glob.glob('data//nifty*.parquet')





import pandas as pd
import quantstats as qs



MAX_REENTRY   = 15
WAIT_TIME    = pd.Timedelta(minutes=10)

CALL_SL_MULT = 1.25
PUT_SL_MULT  = 1.25

CALL_TGT_MULT = 0.35
PUT_TGT_MULT  = 0.35

HEDGE_RATIO = 0.10
USE_HEDGE   = True    

START_TIME      = pd.Timestamp("09:20").time()
FORCE_EXIT_TIME = pd.Timestamp("15:20").time()

CAPITAL = 300000



result = []




for f in sorted(file_path):

    df = pd.read_parquet(f).sort_values("datetime")


    pivot = (
        df.pivot_table(
            index=["datetime", "strike_price"],
            columns="right",
            values="close_opt",
            aggfunc="last"
        )
        .reset_index()
        .dropna(subset=["Call", "Put"])
    )

    pivot["straddle"] = pivot["Call"] + pivot["Put"]

    pivot["ema_5"] = (
        pivot
        .groupby("strike_price")["straddle"]
        .transform(lambda x: x.ewm(span=5, adjust=False).mean())
    )

    pivot["ema_slope"] = (
        pivot
        .groupby("strike_price")["ema_5"]
        .diff()
    )


    position        = False
    reentry_count   = 0
    next_entry_time = pd.Timestamp.min



    for i, row in df.groupby("datetime"):


        if (
            i.time() >= START_TIME and
            not position and
            i >= next_entry_time and
            reentry_count < MAX_REENTRY
        ):

            atm         = row["close_spot"].iloc[0]
            atm_strike  = round(atm / 50) * 50

            atm_row = pivot[
                (pivot["datetime"] == i) &
                (pivot["strike_price"] == atm_strike)
            ]

            if atm_row.empty:
                continue

            atm_straddle = atm_row["straddle"].iloc[0]
            atm_ema5     = atm_row["ema_5"].iloc[0]
            atm_slope    = atm_row["ema_slope"].iloc[0]

           

            if atm_straddle >= atm_ema5:
                continue

            if atm_slope > -1.5:
                continue

            
            ce = row[
                (row["strike_price"] == atm_strike) &
                (row["right"] == "Call")
            ]
            pe = row[
                (row["strike_price"] == atm_strike) &
                (row["right"] == "Put")
            ]

            if ce.empty or pe.empty:
                continue

            call_entry = ce["close_opt"].iloc[0]
            put_entry  = pe["close_opt"].iloc[0]

            

            if USE_HEDGE:

                call_hedge_row = (
                    row[
                        (row["right"] == "Call") &
                        (row["strike_price"] > atm_strike) &
                        (row["close_opt"] <= call_entry * HEDGE_RATIO)
                    ]
                    .sort_values("strike_price")
                    .head(1)
                )

                put_hedge_row = (
                    row[
                        (row["right"] == "Put") &
                        (row["strike_price"] < atm_strike) &
                        (row["close_opt"] <= put_entry * HEDGE_RATIO)
                    ]
                    .sort_values("strike_price", ascending=False)
                    .head(1)
                )

                if call_hedge_row.empty or put_hedge_row.empty:
                    continue

                call_hedge_strike = call_hedge_row["strike_price"].iloc[0]
                put_hedge_strike  = put_hedge_row["strike_price"].iloc[0]

                call_hedge_entry  = call_hedge_row["close_opt"].iloc[0]
                put_hedge_entry   = put_hedge_row["close_opt"].iloc[0]

            else:
                call_hedge_strike = None
                put_hedge_strike  = None
                call_hedge_entry  = 0.0
                put_hedge_entry   = 0.0

            

            call_sl     = call_entry * CALL_SL_MULT
            put_sl      = put_entry  * PUT_SL_MULT
            call_target = call_entry * CALL_TGT_MULT
            put_target  = put_entry  * PUT_TGT_MULT

            entry_time      = i
            straddle_entry  = call_entry + put_entry
            position        = True

            print(
                f"{i} | ENTRY #{reentry_count + 1} | ATM {atm_strike} | "
                f"Straddle {atm_straddle:.2f} < EMA {atm_ema5:.2f} | "
                f"Slope {atm_slope:.4f} | Hedge={USE_HEDGE}"
            )



        if position:

            ce = row[
                (row["strike_price"] == atm_strike) &
                (row["right"] == "Call")
            ]
            pe = row[
                (row["strike_price"] == atm_strike) &
                (row["right"] == "Put")
            ]

            if ce.empty or pe.empty:
                continue

            call_ltp = ce["close_opt"].iloc[0]
            put_ltp  = pe["close_opt"].iloc[0]

            sl_hit   = (call_ltp >= call_sl) or (put_ltp >= put_sl)
            tgt_hit  = (call_ltp <= call_target) or (put_ltp <= put_target)
            time_hit = i.time() >= FORCE_EXIT_TIME

            if sl_hit or tgt_hit or time_hit:

                
                if USE_HEDGE:
                    call_hedge_exit = row[
                        (row["strike_price"] == call_hedge_strike) &
                        (row["right"] == "Call")
                    ]["close_opt"].iloc[0]

                    put_hedge_exit = row[
                        (row["strike_price"] == put_hedge_strike) &
                        (row["right"] == "Put")
                    ]["close_opt"].iloc[0]

                    hedge_pnl = (
                        (call_hedge_exit - call_hedge_entry) +
                        (put_hedge_exit  - put_hedge_entry)
                    )
                else:
                    call_hedge_exit = 0.0
                    put_hedge_exit  = 0.0
                    hedge_pnl       = 0.0

                

                straddle_exit = call_ltp + put_ltp
                pnl = (straddle_entry - straddle_exit) + hedge_pnl

                reason = (
                    "SL" if sl_hit else
                    "TARGET" if tgt_hit else
                    "TIME_EXIT"
                )

                result.append({
                    "entry_time": entry_time,
                    "exit_time": i,
                    "reentry_no": reentry_count + 1,
                    "atm_strike": atm_strike,

                    "call_entry": call_entry,
                    "put_entry": put_entry,
                    "call_exit": call_ltp,
                    "put_exit": put_ltp,

                    "call_hedge_strike": call_hedge_strike,
                    "put_hedge_strike": put_hedge_strike,
                    "call_hedge_entry": call_hedge_entry,
                    "put_hedge_entry": put_hedge_entry,
                    "call_hedge_exit": call_hedge_exit,
                    "put_hedge_exit": put_hedge_exit,

                    "exit_reason": reason,
                    "pnl": pnl,
                    "use_hedge": USE_HEDGE
                })

                print(f"{i} | EXIT ({reason}) | PnL = {pnl:.2f}")

                position        = False
                reentry_count  += 1
                next_entry_time = i + WAIT_TIME



trades = pd.DataFrame(result)



trades["call_entry_exp"]        = trades["call_entry"] * 0.001625
trades["put_entry_exp"]         = trades["put_entry"] * 0.001625
trades["call_exit_exp"]         = trades["call_exit"] * 0.00055
trades["put_exit_exp"]          = trades["put_exit"] * 0.00055
trades["call_hedge_entry_exp"]  = trades["call_hedge_entry"] * 0.00055
trades["put_hedge_entry_exp"]   = trades["put_hedge_entry"] * 0.00055
trades["call_hedge_exit_exp"]   = trades["call_hedge_exit"] * 0.001625
trades["put_hedge_exit_exp"]    = trades["put_hedge_exit"] * 0.001625

trades["total_exp"] = (
    trades["call_entry_exp"] +
    trades["put_entry_exp"] +
    trades["call_exit_exp"] +
    trades["put_exit_exp"] +
    trades["call_hedge_entry_exp"] +
    trades["put_hedge_entry_exp"] +
    trades["call_hedge_exit_exp"] +
    trades["put_hedge_exit_exp"]
)

trades["net_pnl"]    = trades["pnl"] - trades["total_exp"]
trades["pnl_amount"] = trades["net_pnl"] * 75



trades["trade_date"] = trades["entry_time"].dt.normalize()
trades.to_csv('trades.csv')
daily_pnl     = trades.groupby("trade_date")["pnl_amount"].sum()
daily_returns = (daily_pnl / CAPITAL).sort_index()

qs.reports.html(
    returns=daily_returns,
    title="Short Straddle Strategy",
    output='Short Straddle Strategy.html'
)

