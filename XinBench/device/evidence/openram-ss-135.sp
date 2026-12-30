OpenRAM access ratio sweep
.include N.inc
.include P.inc
.include cell
.temp 85
Vdd vdd 0 0.9
Vbl bl 0 0.9
Vbr br 0 PWL(0 0.9 490p 0.9 500p 0)
Vwl wl 0 PWL(0 0 100p 0 110p 0.9 300p 0.9 310p 0 600p 0 610p 0.9 900p 0.9 910p 0)
X0 bl br wl vdd 0 cell_1rw
.ic v(x0.q)=0 v(x0.q_bar)=0.9
.tran 0.2p 1.1n uic
.meas tran disturb max v(x0.q) from=100p to=310p
.meas tran keep find v(x0.q) at=450p
.meas tran finalq find v(x0.q) at=1050p
.meas tran write_delay trig v(wl) val=0.45 rise=2 targ v(x0.q) val=0.45 rise=1 td=600p
.end
