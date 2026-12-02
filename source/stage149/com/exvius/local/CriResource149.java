package com.exvius.local;

import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructStat;
import java.io.*;
import java.net.*;
import java.util.regex.Pattern;

/** A CRI GET over a packaged or installed file. Never opens a URL connection. */
public final class CriResource149 extends HttpURLConnection {
    private static final Pattern RESOURCE = Pattern.compile("(?:en|common_lang|mst|localized_texts|homeMarquee|exvius/equipment-enhancement)/[A-Za-z0-9_./-]+");
    private static final Pattern BUNDLED = Pattern.compile("en/sd/static_banner/gacha/(?:main/09a8d4596cce2277ec836f2beee70588|sub/09a8d4596cce2277ec836f2beee70588_0[1-6])\\.png");
    private static final Object[] LOCKS = new Object[64];
    static {
        for (int i = 0; i < LOCKS.length; i++) LOCKS[i] = new Object();
    }

    private final File source;
    private final byte[] bundled;
    private final File destination;
    private final long size;
    private long offset;

    private CriResource149(URL url, File destination, File source, byte[] bundled) {
        super(url);
        this.destination = destination;
        this.source = source;
        this.bundled = bundled;
        size = bundled != null ? bundled.length : source == null ? 0 : source.length();
    }

    public static Object transferLock(String destination) {
        // The installer uses a fixed .tmp name. Hold this lock across setup, copy and publication.
        if (destination == null) return LOCKS[0];
        String key;
        try { key = new File(destination).getCanonicalPath(); }
        catch (IOException ex) { key = destination; }
        return LOCKS[(key.hashCode() & Integer.MAX_VALUE) % LOCKS.length];
    }

    private static boolean plainResource(String path) {
        if (!RESOURCE.matcher(path).matches()) return false;
        for (String part : path.split("/", -1))
            if (part.isEmpty() || part.startsWith(".")) return false;
        return true;
    }

    public static URL sourceURL(String address, String target) throws IOException {
        if (address == null || target == null) throw new IOException("Missing CRI request");
        if (address.equals(target) && new File(target).isAbsolute()) return new File(target).toURI().toURL();
        if (!address.regionMatches(true, 0, "https://", 0, 8) &&
            !address.regionMatches(true, 0, "http://", 0, 7)) throw new IOException("Unknown CRI source");
        try { return new URL(address); }
        catch (MalformedURLException ex) { throw new IOException("Invalid CRI source", ex); }
    }

    private static File destination(String target, File filesDir) throws IOException {
        if (target == null || filesDir == null) throw new IOException("Missing CRI destination");
        File root = filesDir.getCanonicalFile();
        String destPath = new File(target).getAbsolutePath();
        String rootPrefix = filesDir.getAbsolutePath() + File.separator;
        String canonicalPrefix = root.getPath() + File.separator;
        String relative;
        if (destPath.startsWith(rootPrefix)) relative = destPath.substring(rootPrefix.length());
        else if (destPath.startsWith(canonicalPrefix)) relative = destPath.substring(canonicalPrefix.length());
        else {
            String legacy = canonicalPrefix.replaceFirst("^/data/user/0/", "/data/data/");
            if (legacy.equals(canonicalPrefix) || !destPath.startsWith(legacy) ||
                    !new File(legacy).getCanonicalFile().equals(root))
                throw new IOException("CRI destination outside resource root");
            relative = destPath.substring(legacy.length());
        }
        if (!plainResource(relative) || relative.endsWith(".tmp")) throw new IOException("Invalid CRI resource destination");
        File dest = new File(root, relative);
        File temp = new File(dest.getPath() + ".tmp");
        if (!dest.equals(dest.getCanonicalFile()) || !temp.equals(temp.getCanonicalFile()))
            throw new IOException("Indirect CRI destination");
        try {
            StructStat st = Os.lstat(temp.getPath());
            if (!OsConstants.S_ISREG(st.st_mode) || st.st_nlink != 1)
                throw new IOException("Indirect CRI temporary");
        } catch (ErrnoException ex) {
            if (ex.errno != OsConstants.ENOENT) throw new IOException("Unreadable CRI temporary", ex);
        }
        return dest;
    }

    static String resourcePath(URL url, String target, File filesDir) throws IOException {
        if ("file".equals(url.getProtocol())) {
            File dest = destination(target, filesDir);
            try {
                if (!new File(url.toURI()).getCanonicalFile().equals(dest)) throw new IOException("Unexpected local source");
            } catch (URISyntaxException ex) { throw new IOException("Invalid local URI", ex); }
            return dest.getPath().substring(filesDir.getCanonicalPath().length());
        }
        String key;
        try { key = url.toURI().getPath(); }
        catch (URISyntaxException ex) { throw new IOException("Invalid resource URI", ex); }
        if (key == null || !key.startsWith("/")) throw new IOException("Invalid resource path");
        return key.startsWith("/banner/") ? key.substring(7) : key;
    }

    static HttpURLConnection open(URL url, String target, File filesDir, byte[] verifiedBundle, String validatedImage) throws IOException {
        File root = filesDir.getCanonicalFile();
        File targetFile = destination(target, filesDir);
        String key = resourcePath(url, target, filesDir).substring(1);
        File found = null;
        byte[] bytes = null;
        if (plainResource(key)) {
            if (BUNDLED.matcher(key).matches()) {
                // Stage140's existing reader checks the complete path, length and SHA-256.
                bytes = verifiedBundle;
            } else if (validatedImage != null) {
                // Stage143 validated this recognized Summon image. An empty result is a miss.
                File checked = new File(validatedImage);
                if (!validatedImage.isEmpty() && checked.isAbsolute() &&
                    checked.equals(checked.getCanonicalFile()) && checked.getPath().startsWith(root + "/") &&
                    checked.isFile() && checked.length() > 0) found = checked;
            } else {
                for (String prefix : new String[]{"", "exvius/data/static/overlay/", "exvius/data/static/client/files/"}) {
                    File file = new File(root, prefix + key);
                    if ("file".equals(url.getProtocol()) && file.equals(targetFile)) continue;
                    if (file.equals(file.getCanonicalFile()) && file.isFile() && file.length() > 0) {
                        found = file;
                        break;
                    }
                }
                if (found == null && key.startsWith("en/sd/static_banner/marquee/")) {
                    File file = new File(new File(root, "homeMarquee"), new File(key).getName());
                    if (!("file".equals(url.getProtocol()) && file.equals(targetFile)) &&
                        file.equals(file.getCanonicalFile()) && file.isFile() && file.length() > 0) found = file;
                }
            }
        }
        if (found != null || bytes != null) {
            File parent = targetFile.getParentFile();
            if (!parent.isDirectory() && !parent.mkdirs() && !parent.isDirectory())
                throw new IOException("Cannot prepare local resource directory");
            if (!parent.equals(parent.getCanonicalFile())) throw new IOException("Indirect resource directory");
        }
        return new CriResource149(url, targetFile, found, bytes);
    }

    @Override public void connect() {
        if (connected) return;
        String range = getRequestProperty("Range");
        responseCode = size > 0 && size <= Integer.MAX_VALUE ? 200 : 404;
        if (responseCode == 200 && range != null) {
            responseCode = 416;
            if (range.matches("(?i)bytes=[0-9]+-")) {
                try {
                    long start = Long.parseLong(range.substring(6, range.length() - 1));
                    if (start < size) { offset = start; responseCode = 206; }
                } catch (NumberFormatException ignored) { /* out of range */ }
            }
        }
        connected = true;
    }

    @Override public int getResponseCode() { connect(); return responseCode; }
    @Override public int getContentLength() { return getResponseCode() >= 400 ? 0 : (int)(size - offset); }
    @Override public InputStream getInputStream() throws IOException {
        if (getResponseCode() >= 400) throw new IOException("Local resource status " + responseCode);
        if (bundled != null) return new ByteArrayInputStream(bundled, (int)offset, (int)(size - offset));
        FileInputStream in = new FileInputStream(source);
        try {
            if (in.getChannel().size() != size) throw new IOException("Local resource size changed");
            in.getChannel().position(offset);
            return in;
        } catch (IOException ex) {
            in.close();
            throw ex;
        }
    }
    @Override public void disconnect() {}
    @Override public boolean usingProxy() { return false; }

    private boolean matches(File candidate) throws IOException {
        if (!candidate.isFile() || !candidate.equals(candidate.getCanonicalFile()) || candidate.length() != size)
            return false;
        try (DataInputStream expected = new DataInputStream(bundled == null
                 ? new FileInputStream(source) : new ByteArrayInputStream(bundled));
             DataInputStream actual = new DataInputStream(new FileInputStream(candidate))) {
            byte[] a = new byte[32768], b = new byte[a.length];
            for (long left = size; left > 0;) {
                int length = (int)Math.min(left, a.length);
                expected.readFully(a, 0, length);
                actual.readFully(b, 0, length);
                for (int i = 0; i < length; i++) if (a[i] != b[i]) return false;
                left -= length;
            }
            return expected.read() < 0 && actual.read() < 0;
        }
    }

    public static boolean publish(HttpURLConnection connection, File temporary, File destination) {
        CriResource149 resource = (CriResource149)connection;
        try {
            File dest = destination.getCanonicalFile();
            File temp = temporary.getCanonicalFile();
            if (!dest.equals(resource.destination) || !temp.equals(new File(dest.getPath() + ".tmp"))
                    || resource.getResponseCode() >= 400 || !resource.matches(temp)) return false;
            try { Os.link(temp.getPath(), dest.getPath()); }
            catch (ErrnoException ex) {
                if (ex.errno != OsConstants.EEXIST || !resource.matches(dest)) return false;
            }
            // The verified destination is complete even if the OS retains a temporary link.
            temp.delete();
            return true;
        } catch (IOException ex) { return false; }
    }
}
