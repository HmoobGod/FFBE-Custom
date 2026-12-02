package android.system;
public class OsConstants {
    public static final int EEXIST=17, ENOENT=2;
    public static boolean S_ISREG(int mode){return (mode & 0170000)==0100000;}
}
