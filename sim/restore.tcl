# restore.tcl - probe every node in tb_top and show them all in a Waveform window.
# Load at GUI startup:  xrun ... -gui -input sim/restore.tcl
# Load into a session already open: source sim/restore.tcl  (at the SimVision command line)
#
# `probe -create tb_top -depth all -all` is the same proven line used by sim/waves.tcl
# for the batch (non-GUI) waveform dump; this script reuses it, then opens a window and
# adds every probed signal to it.
probe -create tb_top -depth all -all
window create -wave -name tb_top_waves
waveform using tb_top_waves
waveform add -signals [getsignals -r /tb_top]
