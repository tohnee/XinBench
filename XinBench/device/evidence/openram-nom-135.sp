OpenRAM access ratio sweep
.include N.inc
.include P.inc
.include cell
.temp 25
Vdd vdd 0 1.0
Vbl bl 0 1.0
Vbr br 0 PWL(0 1.0 490p 1.0 500p 0)
Vwl wl 0 PWL(0 0 100p 0 110p 1.0 300p 1.0 310p 0 600p 0 610p 1.0 900p 1.0 910p 0)
X0 bl br wl vdd 0 cell_1rw
.ic v(x0.q)=0 v(x0.q_bar)=1.0
.tran 0.2p 1.1n uic
.meas tran disturb max v(x0.q) from=100p to=310p
.meas tran keep find v(x0.q) at=450p
.meas tran finalq find v(x0.q) at=1050p
.meas tran write_delay trig v(wl) val=0.5 rise=2 targ v(x0.q) val=0.5 rise=1 td=600p
.end
