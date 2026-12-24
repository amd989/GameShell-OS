	@ Where core 0 goes when it wakes: the chip's start code checks this block, starts it, and it jumps into the second
	@ boot loader's secure code. build.sh puts the address in and signs it (mkimage -T sunxi_egon).
	.arm
	ldr	pc, =ENTRY
