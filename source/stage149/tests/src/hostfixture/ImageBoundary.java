package hostfixture;
import java.nio.file.*;
/** Downstream Android bitmap validator boundary in the decoded-reply fixture. */
public class ImageBoundary {
    public static String materializedPath(String relative){
        if(relative.endsWith("/unbundled.png")){
            try {
                byte[] b=Files.readAllBytes(Path.of(System.getProperty("worker.test.root")).resolve(relative));
                if(b.length!=4 || b[0]!=1) throw new AssertionError("missing corrupt fixture");
            } catch(java.io.IOException e){ throw new AssertionError(e); }
            System.setProperty("worker.test.imageVisited","true");
        }
        return "";
    }
}
