"""
@pyne

This code was compiled by PyneComp — the Pine Script to Python compiler.
Accessible via PyneSys: https://pynesys.io
Run with open-source PyneCore: https://pynecore.org
"""
from pynecore.core.pine_cast import cast_int
from pynecore.lib import (
    alertcondition, bar_index, bgcolor, close, color, high, hour, input,
    label, location, low, math, na, nz, plot, plotshape, request, script, shape, size, string,
    syminfo, ta, time, volume, yloc
)
from pynecore.types import Persistent, PersistentSeries, Series


@script.indicator("v6 TSA QQE MOD + Hull + Vol-Osc", overlay=True)
def main(
    src: Series[float] = input(close, "Hull source"),
    modeSwitch=input.string("Hma", "Hull variation", options=("Hma", "Thma", "Ehma")),
    length=input.int(55, "Hull length"),
    lengthMult=input.float(1.0, "Length multiplier"),
    useHtf=input.bool(False, "Use higher-TF Hull?"),
    htf=input.timeframe("240", "Higher TF"),
    visualSwitch=input.bool(True, "Show band?"),
    thickness=input.int(1, "Hull thickness"),
    transpBand=input.int(40, "Band transparency", step=5),
    rsiLenP=input.int(6, "Primary RSI length"),
    rsiSmoothP=input.int(5, "Primary RSI smoothing"),
    qqeFactP=input.float(3.0, "Primary QQE factor"),
    thrP=input.float(3.0, "Primary threshold"),
    srcP: Series[float] = input.source(close, "Primary RSI source"),
    rsiLenS=input.int(6, "Secondary RSI length"),
    rsiSmoothS=input.int(5, "Secondary RSI smoothing"),
    qqeFactS=input.float(1.61, "Secondary QQE factor"),
    thrS=input.float(3.0, "Secondary threshold"),
    srcS: Series[float] = input.source(close, "Secondary RSI source"),
    bbLen=input.int(50, "BB length"),
    bbMult=input.float(0.35, "BB multiplier", step=0.1),
    vShortLen=input.int(5, "Vol short length"),
    vLongLen=input.int(10, "Vol long length"),
    tradingStart=input.int(7, "Trading Start Hour", minval=0, maxval=23),
    tradingEnd=input.int(20, "Trading End Hour", minval=0, maxval=23),
    bgColor=input.color(color.new(color.red, 95), "Background Color"),
    atrLen=input.int(14, "ATR length"),
    volZLen=input.int(50, "Volume-Z length"),
    useBias=input.bool(False, "VWAP Bias?"),
    biasTol=input.float(0.002, "Bias-Toleranz", step=0.001)
):
    def HMA(_s, _l):
        return ta.wma(2 * ta.wma(_s, _l / 2) - ta.wma(_s, _l), cast_int(math.sqrt(_l)))

    def EHMA(_s, _l):
        return ta.ema(2 * ta.ema(_s, _l / 2) - ta.ema(_s, _l), cast_int(math.sqrt(_l)))

    def THMA(_s, _l):
        return ta.wma(ta.wma(_s, _l / 3) * 3 - ta.wma(_s, _l / 2) - ta.wma(_s, _l), _l)

    def Mode(ms, s, l):
        return HMA(s, l) if ms == 'Hma' else EHMA(s, l) if ms == 'Ehma' else THMA(s, l / 2)

    _hull = Mode(modeSwitch, src, cast_int(length * lengthMult))
    HULL: Series = request.security(syminfo.tickerid, htf, _hull) if useHtf else _hull
    MHULL = HULL
    SHULL = HULL[2]

    hullColor = color.green if HULL > HULL[2] else color.red
    plot(MHULL, 'MHULL', color=hullColor, linewidth=thickness)
    plot(SHULL if visualSwitch else na, 'SHULL', color=hullColor, linewidth=thickness)

    hullUp = HULL > HULL[2]
    hullDn = HULL < HULL[2]

    def calcQQE(l, sm, qf, s):
        wl = l * 2 - 1
        rsi = ta.rsi(s, l)
        rsis: Series = ta.ema(rsi, sm)
        atr = math.abs(rsis[1] - rsis)
        atrs = ta.ema(atr, wl)
        dAtr = atrs * qf
        longBand: PersistentSeries[float] = na(float)
        shortBand: PersistentSeries[float] = na(float)
        dir: PersistentSeries[int] = 0
        newSBand = rsis + dAtr
        newLBand = rsis - dAtr
        longBand = math.max(nz(longBand[1]), newLBand) if rsis[1] > nz(longBand[1]) and rsis > nz(longBand[1]) else newLBand
        shortBand = math.min(nz(shortBand[1]), newSBand) if rsis[1] < nz(shortBand[1]) and rsis < nz(shortBand[1]) else newSBand
        dir = 1 if ta.cross(rsis, nz(shortBand[1])) else -1 if ta.cross(nz(longBand[1]), rsis) else nz(dir[1])

        trendLine = longBand if dir == 1 else shortBand
        return (trendLine, rsis)

    pQQE, pRSI = calcQQE(rsiLenP, rsiSmoothP, qqeFactP, srcP)
    sQQE, sRSI = calcQQE(rsiLenS, rsiSmoothS, qqeFactS, srcS)

    bbBasis = ta.sma(pQQE - 50, bbLen)
    bbDev = bbMult * ta.stdev(pQQE - 50, bbLen)
    bbUp = bbBasis + bbDev
    bbDn = bbBasis - bbDev

    qqeUp: Series = sRSI - 50 > thrS and pRSI - 50 > bbUp
    qqeDn: Series = sRSI - 50 < -thrS and pRSI - 50 < bbDn
    qqeUp1st = qqeUp and (not qqeUp[1])
    qqeDn1st = qqeDn and (not qqeDn[1])

    vShort = ta.ema(volume, vShortLen)
    vLong = ta.ema(volume, vLongLen)
    osc = 100 * (vShort - vLong) / vLong
    plot(osc, 'Volume Osc', color=color.blue)
    volOK = osc > 0

    currentHour = hour(time)
    inTradingHours = currentHour >= tradingStart and currentHour < tradingEnd
    bgcolor(bgColor if inTradingHours else na, title='Trading Hours Background')

    longSignal = qqeUp1st and hullUp and volOK
    shortSignal = qqeDn1st and hullDn and volOK

    atr = ta.atr(atrLen)
    atrMed = ta.sma(atr, 20)
    highVol = atr > atrMed * 1.05

    volZ = (volume - ta.sma(volume, volZLen)) / ta.stdev(volume, volZLen)
    volSpike = volZ > 0.5

    vwapSess = ta.vwap(close)
    biasLong = close > vwapSess * (1 - biasTol) if useBias else True
    biasShort = close < vwapSess * (1 + biasTol) if useBias else True

    volGate = highVol or volSpike

    validLong = longSignal and volGate and biasLong
    validShort = shortSignal and volGate and biasShort

    plotshape(validLong, title='LONG', location=location.belowbar, style=shape.labelup, color=color.lime, text='L', size=size.tiny)

    plotshape(validShort, title='SHORT', location=location.abovebar, style=shape.labeldown, color=color.red, text='S', size=size.tiny)

    if validLong:
        label.new(bar_index, low, string.format('{0,date,dd-MM} {0,time,HH:mm}', time), style=label.style_label_up, color=color.lime, textcolor=color.black, yloc=yloc.belowbar, size=size.large)

    if validShort:
        label.new(bar_index, high, string.format('{0,date,dd-MM} {0,time,HH:mm}', time), style=label.style_label_down, color=color.red, textcolor=color.white, yloc=yloc.abovebar, size=size.large)

    lastSignalBar: Persistent[int] = na(int)
    if validLong or validShort:
        lastSignalBar = bar_index

    timeoutBars: int = 10
    barsSinceSignal = na if na(lastSignalBar) else bar_index - lastSignalBar
    timedOut = barsSinceSignal >= timeoutBars

    plotshape(timedOut, location=location.top, style=shape.flag, color=color.orange, title='Timeout Warning', text='T/O')

    alertcondition(validLong, title='Long signal', message='Qualifiziertes LONG-Signal')
    alertcondition(validShort, title='Short signal', message='Qualifiziertes SHORT-Signal')
    alertcondition(timedOut, title='Timeout Alert', message='Signal laeuft zu lange - moeglicher Time-Exit')
