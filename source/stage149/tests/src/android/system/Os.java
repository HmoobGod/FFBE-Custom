package android.system;
import java.nio.file.*;
import java.util.Map;
public class Os {
    public static StructStat lstat(String name) throws ErrnoException {
        try {
            StructStat stat=new StructStat();
            Map<String,Object> attrs=Files.readAttributes(Path.of(name),"unix:nlink,mode",LinkOption.NOFOLLOW_LINKS);
            stat.st_nlink=((Number)attrs.get("nlink")).longValue();
            stat.st_mode=((Number)attrs.get("mode")).intValue();
            return stat;
        } catch(NoSuchFileException e){throw new ErrnoException("lstat",OsConstants.ENOENT);}
        catch(java.io.IOException e){throw new ErrnoException("lstat",5);}
    }
    public static void link(String oldPath,String newPath) throws ErrnoException {
        try { Files.createLink(Path.of(newPath),Path.of(oldPath)); }
        catch(FileAlreadyExistsException e){throw new ErrnoException("link",OsConstants.EEXIST);}
        catch(java.io.IOException e){throw new ErrnoException("link",5);}
    }
}
