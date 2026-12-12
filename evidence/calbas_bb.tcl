# black-box a BASIC location the disk ROM CALBASes: registers, work-area cells, the stack words, at entry and return
set ::bbset {0x54F7 0x6C1C 0x4253 0x6B24}
proc bbw {a} { expr {[debug read memory $a] | ([debug read memory [expr {$a+1}]] << 8)} }
proc bbram {} {
  set s ""
  foreach {n a} {TXTTAB 0xF676 VARTAB 0xF6C2 ARYTAB 0xF6C4 STREND 0xF6C6 FRETOP 0xF69B CURLIN 0xF41C PTRFIL 0xF864 SAVTXT 0xF6AF SAVSTK 0xF6B1 STKTOP 0xF674 DATPTR 0xF6C8 TEMP 0xF6A7 OLDTXT 0xF6C0} { append s [format { %s=%04X} $n [bbw $a]] }
  binary scan [debug read_block memory 0xF87C 1] H* f; append s " F87C=$f"
  binary scan [debug read_block memory 0x8000 24] H* t; append s " 8000:$t"
  return $s
}
proc bbregs {} { format {af=%04X bc=%04X de=%04X hl=%04X ix=%04X iy=%04X sp=%04X} [reg af] [reg bc] [reg de] [reg hl] [reg ix] [reg iy] [reg sp] }
proc bbstk {} { set s ""; for {set i 0} {$i < 8} {incr i} { append s [format {%04X } [bbw [expr {[reg sp]+2*$i}]]] }; return $s }
proc bbin {} {
  if {$::zn >= 3000} return; incr ::zn
  set ix [format 0x%04X [reg ix]]
  puts $::zf "IN  $ix t=[format %.3f [machine_info time]] [bbregs] stk=[bbstk]"
  puts $::zf "    [bbram]"
  set ret [bbw [reg sp]]; set sp2 [expr {[reg sp]+2}]
  set ::bbid($sp2) [debug set_bp $ret "\[reg sp\] == $sp2" "bbout $ix $sp2"]
  flush $::zf
}
proc bbout {ix sp2} {
  puts $::zf "OUT $ix t=[format %.3f [machine_info time]] [bbregs] stk=[bbstk]"
  puts $::zf "    [bbram]"
  flush $::zf
  if {[info exists ::bbid($sp2)]} { debug remove_bp $::bbid($sp2); unset ::bbid($sp2) }
}
debug set_bp 0x0159 {$::arm && [pc_in_slot 0] && [lsearch -exact $::bbset [format 0x%04X [reg ix]]] >= 0} { bbin }
