# src/strategy.py

from src.ai_engine import AIEngine
from src.ai.confidence_model import ConfidenceModel
from market_structure import analyze_market_structure


def generate_signals(df):

    signals = [0] * len(df)

    ai = AIEngine()
    confidence_model = ConfidenceModel()


    # ============================
    # DEBUG COUNTERS
    # ============================

    trend_pass = 0
    structure_pass = 0
    rsi_pass = 0
    pullback_pass = 0
    volume_pass = 0
    candle_pass = 0
    ai_pass = 0
    confidence_pass = 0



    # ============================
    # MARKET STRUCTURE
    # ============================

    try:

        events = analyze_market_structure(df)

        bullish_structure = set()


        for e in events:

            if e.direction == "BULLISH":

                bullish_structure.add(e.index)


    except Exception:

        bullish_structure = set()



    last_trade = -100



    # ============================
    # MAIN LOOP
    # ============================

    for i in range(200, len(df)):


        if i - last_trade < 15:

            continue



        price = df.close.iloc[i]



        # ============================
        # TREND
        # ============================

        trend = (

            df.EMA20.iloc[i]
            >
            df.EMA50.iloc[i]

            and

            df.EMA50.iloc[i]
            >
            df.EMA200.iloc[i]

        )


        if trend:

            trend_pass += 1

        else:

            continue




        # ============================
        # STRUCTURE
        # ============================

        structure = False


        for x in range(max(0, i-50), i):

            if x in bullish_structure:

                structure = True
                break



        if len(bullish_structure) == 0:

            structure = True



        if structure:

            structure_pass += 1

        else:

            continue




        # ============================
        # RSI
        # ============================

        rsi = df.RSI.iloc[i]


        rsi_ok = (

            35 < rsi < 75

        )


        if rsi_ok:

            rsi_pass += 1

        else:

            continue




        # ============================
        # PULLBACK
        # ============================

        recent_high = df.high.iloc[i-20:i].max()

        recent_low = df.low.iloc[i-20:i].min()


        midpoint = (

            recent_low

            +

            (recent_high - recent_low) * 0.5

        )


        pullback = price <= midpoint


        if pullback:

            pullback_pass += 1

        else:

            continue




        # ============================
        # VOLUME
        # ============================

        volume = True


        if "volume" in df.columns:


            avg_volume = (

                df.volume.iloc[i-20:i]

                .mean()

            )


            volume = (

                df.volume.iloc[i]

                >

                avg_volume

            )



        if volume:

            volume_pass += 1

        else:

            continue




        # ============================
        # CANDLE
        # ============================

        candle = (

            df.close.iloc[i]

            >

            df.open.iloc[i]

        )


        if candle:

            candle_pass += 1

        else:

            continue




        # ============================
        # AI ENGINE
        # ============================


        volatility = (

            df.ATR.iloc[i]

            /

            df.close.iloc[i]

        )



        ai_result = ai.evaluate_trade(

            trend=True,

            rsi=rsi,

            volatility=volatility

        )



        if ai_result["decision"] not in [

            "BUY",
            "STRONG_BUY"

        ]:

            continue



        ai_pass += 1




        # ============================
        # CONFIDENCE MODEL
        # ============================


        confidence = confidence_model.calculate(

            trend=trend,

            structure=structure,

            rsi=rsi_ok,

            pullback=pullback,

            volume=volume,

            candle=candle

        )



        if confidence["level"] not in [

            "HIGH",

            "VERY HIGH"

        ]:

            continue



        confidence_pass += 1




        # ============================
        # FINAL SIGNAL
        # ============================


        signals[i] = 1

        last_trade = i




    # ============================
    # DEBUG
    # ============================

    print("\nSIGNAL DEBUG")
    print("----------------")
    print("trend:", trend_pass)
    print("structure:", structure_pass)
    print("rsi:", rsi_pass)
    print("pullback:", pullback_pass)
    print("volume:", volume_pass)
    print("candle:", candle_pass)
    print("AI approved:", ai_pass)
    print("Confidence approved:", confidence_pass)
    print("signals:", sum(signals))
    print("----------------")



    return signals