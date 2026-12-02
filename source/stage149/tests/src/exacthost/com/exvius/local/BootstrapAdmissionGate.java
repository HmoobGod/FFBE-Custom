package com.exvius.local;
public class BootstrapAdmissionGate {
    public static void requireGameplayAdmission(){
        if (Boolean.getBoolean("worker.test.gateClosed")) throw new IllegalStateException("closed fixture");
    }
}
