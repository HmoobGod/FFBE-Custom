.text
.p2align 3
.global fixed144
fixed144:
    ldr s0, [x0, #0x120]
    stp x8, x9, [sp, #-32]!
    str q1, [sp, #16]
    ldrb w8, [x0, #0x150]
    cbnz w8, done
    ldr x8, control
    ldr w9, [x8]
    cbz w9, done
    ldr x9, [x8, #16]
    eor x9, x9, x0
    cbnz x9, done
    ldr x8, [x8, #8]
    mrs x9, tpidr_el0
    eor x8, x8, x9
    cbnz x8, done
    mrs x9, nzcv
    fcmp s0, #0.0
    b.le restore
    fmov s1, #0.25
    fcmp s0, s1
    b.hi restore
    fmov s1, #3.0
    fmul s0, s0, s1
restore:
    msr nzcv, x9
done:
    ldr q1, [sp, #16]
    ldp x8, x9, [sp], #32
.global exit144
exit144:
    b exit144_local
exit144_local = exit144
.p2align 3
control:
    .quad 0
.global thread144
thread144:
    hint #34
    mrs x0, tpidr_el0
    ret
