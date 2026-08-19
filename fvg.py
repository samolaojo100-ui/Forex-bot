from dataclasses import dataclass
from typing import List
import pandas as pd



# ==========================================================
# Fair Value Gap
# ==========================================================

@dataclass
class FairValueGap:

    index: int

    direction: str

    upper: float

    lower: float




# ==========================================================
# Detector
# ==========================================================

class FairValueGapDetector:


    def detect(
        self,
        df: pd.DataFrame,
        lookback: int = 100
    ) -> List[FairValueGap]:


        gaps = []


        if len(df) < 3:

            return gaps



        # only scan recent candles
        start = max(
            2,
            len(df) - lookback
        )



        for i in range(start, len(df)):


            candle1 = df.iloc[i-2]

            candle3 = df.iloc[i]



            # ============================
            # Bullish FVG
            # ============================

            if candle1["high"] < candle3["low"]:


                gaps.append(

                    FairValueGap(

                        index=i,

                        direction="BULLISH",

                        upper=float(
                            candle3["low"]
                        ),

                        lower=float(
                            candle1["high"]
                        )

                    )

                )



            # ============================
            # Bearish FVG
            # ============================

            elif candle1["low"] > candle3["high"]:


                gaps.append(

                    FairValueGap(

                        index=i,

                        direction="BEARISH",

                        upper=float(
                            candle1["low"]
                        ),

                        lower=float(
                            candle3["high"]
                        )

                    )

                )



        return gaps





# ==========================================================
# Public Function
# ==========================================================

def detect_fvg(df: pd.DataFrame):


    detector = FairValueGapDetector()


    return detector.detect(
        df,
        lookback=100
    )