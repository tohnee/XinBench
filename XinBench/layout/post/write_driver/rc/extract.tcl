proc reject_candidate {message} {set f [open extraction-rejection.txt w]; puts $f $message; close $f; error $message}
if {[catch {
drc off
tech load "/workspace/XinBench/layout/post/write_driver/rc/support/freepdk45.tech"
if {[tech name] ne "freepdk45"} {error "Wrong technology"}
gds readonly false
gds read extraction.gds
if {[cellname list exists "write_driver"] eq "0"} {reject_candidate "Missing top cell"}
load "write_driver"
select top cell
expand
if {[port "LBPORT_3027c91d769dbbc2_0" index] eq ""} {port "LBPORT_3027c91d769dbbc2_0" make [expr {[port last] + 1}]}
if {[port "LBPORT_3027c91d769dbbc2_0" index] ne "1"} {port "LBPORT_3027c91d769dbbc2_0" index 1 -force}
if {[port "LBPORT_3027c91d769dbbc2_0" index] ne "1"} {reject_candidate "Missing or ambiguous port"}
if {[port "LBPORT_3027c91d769dbbc2_1" index] eq ""} {port "LBPORT_3027c91d769dbbc2_1" make [expr {[port last] + 1}]}
if {[port "LBPORT_3027c91d769dbbc2_1" index] ne "2"} {port "LBPORT_3027c91d769dbbc2_1" index 2 -force}
if {[port "LBPORT_3027c91d769dbbc2_1" index] ne "2"} {reject_candidate "Missing or ambiguous port"}
if {[port "LBPORT_3027c91d769dbbc2_2" index] eq ""} {port "LBPORT_3027c91d769dbbc2_2" make [expr {[port last] + 1}]}
if {[port "LBPORT_3027c91d769dbbc2_2" index] ne "3"} {port "LBPORT_3027c91d769dbbc2_2" index 3 -force}
if {[port "LBPORT_3027c91d769dbbc2_2" index] ne "3"} {reject_candidate "Missing or ambiguous port"}
if {[port "LBPORT_3027c91d769dbbc2_3" index] eq ""} {port "LBPORT_3027c91d769dbbc2_3" make [expr {[port last] + 1}]}
if {[port "LBPORT_3027c91d769dbbc2_3" index] ne "4"} {port "LBPORT_3027c91d769dbbc2_3" index 4 -force}
if {[port "LBPORT_3027c91d769dbbc2_3" index] ne "4"} {reject_candidate "Missing or ambiguous port"}
if {[port "LBPORT_3027c91d769dbbc2_4" index] eq ""} {port "LBPORT_3027c91d769dbbc2_4" make [expr {[port last] + 1}]}
if {[port "LBPORT_3027c91d769dbbc2_4" index] ne "5"} {port "LBPORT_3027c91d769dbbc2_4" index 5 -force}
if {[port "LBPORT_3027c91d769dbbc2_4" index] ne "5"} {reject_candidate "Missing or ambiguous port"}
if {[port "LBPORT_3027c91d769dbbc2_5" index] eq ""} {port "LBPORT_3027c91d769dbbc2_5" make [expr {[port last] + 1}]}
if {[port "LBPORT_3027c91d769dbbc2_5" index] ne "6"} {port "LBPORT_3027c91d769dbbc2_5" index 6 -force}
if {[port "LBPORT_3027c91d769dbbc2_5" index] ne "6"} {reject_candidate "Missing or ambiguous port"}
extract style "spice3(sim)"
extract warn all
extract all
ext2spice default
ext2spice format ngspice
ext2spice scale off
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice global off
ext2spice short resistor
ext2spice extresist off
ext2spice cthresh infinite
ext2spice -o topology.spice
extresist threshold 0
extresist minres 0
extresist mindelay 0
extresist simplify off
extresist all
ext2spice default
ext2spice format ngspice
ext2spice scale off
ext2spice hierarchy off
ext2spice subcircuit top on
ext2spice global off
ext2spice merge none
ext2spice short none
ext2spice extresist on
ext2spice rthresh infinite
ext2spice cthresh 0
ext2spice -o extracted.spice
file copy -- "write_driver.ext" extraction.ext
file copy -- "write_driver.res.ext" resistance.ext
feedback save feedback.tcl
set done [open complete.txt w]
puts $done "extraction complete"
close $done
} detail]} {puts stderr "EXTRACTION_ERROR: $detail"; exit 1}
quit -noprompt
