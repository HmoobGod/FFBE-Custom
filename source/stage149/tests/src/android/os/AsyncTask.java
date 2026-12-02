package android.os;
import java.util.concurrent.Executor;
public abstract class AsyncTask<P,A,R> {
    public static final Executor THREAD_POOL_EXECUTOR = Runnable::run;
    private boolean cancelled;
    public boolean cancel(boolean interrupt) { cancelled=true; return true; }
    public boolean isCancelled() { return cancelled; }
    protected abstract R doInBackground(P... input);
    protected void onPostExecute(R result) {}
    protected void onCancelled() {}
    public AsyncTask<P,A,R> execute(P... input) { return executeOnExecutor(THREAD_POOL_EXECUTOR,input); }
    public AsyncTask<P,A,R> executeOnExecutor(Executor e,P... input) {
        e.execute(() -> onPostExecute(doInBackground(input))); return this;
    }
}
