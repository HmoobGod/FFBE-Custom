package android.content;
import java.io.File;
import android.content.res.AssetManager;
public class Context {
    public File getFilesDir(){return new File(System.getProperty("worker.test.root"));}
    public AssetManager getAssets(){return new AssetManager();}
}
