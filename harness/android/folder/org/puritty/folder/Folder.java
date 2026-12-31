package org.puritty.folder;

import android.app.Activity;
import android.content.*;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;
import android.widget.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

/** Whether a folder picked in the system's picker, a Chromebook's Linux files say, can be listed and written (docs/android.md AN15). */
public final class Folder extends Activity {
  private TextView said;
  private final StringBuilder all = new StringBuilder();
  private static final String[] COLUMNS = {Document.COLUMN_DISPLAY_NAME, Document.COLUMN_MIME_TYPE, Document.COLUMN_SIZE};

  @Override public void onCreate(Bundle state) {
    super.onCreate(state);
    LinearLayout column = new LinearLayout(this);
    column.setOrientation(LinearLayout.VERTICAL);
    column.setPadding(40, 40, 40, 40);
    column.setFitsSystemWindows(true);
    Button pick = new Button(this), copy = new Button(this);
    pick.setText("Pick a folder");
    pick.setOnClickListener(v -> {
      try { startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), 1); }
      catch (ActivityNotFoundException e) { say("There is no folder picker: " + e); }
    });
    copy.setText("Copy the report");
    copy.setOnClickListener(v -> getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText("report", all)));
    said = new TextView(this);
    said.setTextIsSelectable(true);
    ScrollView scroll = new ScrollView(this);
    scroll.addView(said);
    column.addView(pick);
    column.addView(copy);
    column.addView(scroll);
    setContentView(column);
    say("Pick your Linux files, or a folder in them. A file named puritty-folder-test-... is made in the folder, read back and deleted. Nothing else is changed.");
    say("Android " + Build.VERSION.RELEASE + ", " + Build.MANUFACTURER + " " + Build.MODEL);
  }
  private void say(String line) { runOnUiThread(() -> { all.append(line).append("\n\n"); said.setText(all); }); }

  @Override protected void onActivityResult(int request, int result, Intent data) {
    if (result != RESULT_OK || data == null || data.getData() == null) { say("Nothing was picked."); return; }
    Uri tree = data.getData();
    say("PICKED " + tree);
    int both = Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION;
    step("REMEMBERED", () -> { getContentResolver().takePersistableUriPermission(tree, both); return "yes, for the next start too"; });
    new Thread(() -> {
      Uri top = DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree));
      step("LISTED", () -> listed(tree));
      Uri[] made = new Uri[1];
      byte[] words = "made by puritty's folder test\n".getBytes(StandardCharsets.UTF_8);
      step("FILE MADE", () -> {
        made[0] = DocumentsContract.createDocument(getContentResolver(), top, "application/octet-stream", "puritty-folder-test-" + System.currentTimeMillis());
        if (made[0] == null) throw new IOException("the system answered with no file");
        return "yes, " + made[0];
      });
      if (made[0] == null) return;
      step("WRITTEN", () -> { try (OutputStream out = getContentResolver().openOutputStream(made[0], "wt")) { out.write(words); } return words.length + " bytes"; });
      step("READ BACK", () -> { try (InputStream in = getContentResolver().openInputStream(made[0])) { return Arrays.equals(in.readNBytes(1000), words) ? "the same" : "NOT the same"; } });
      step("DELETED", () -> DocumentsContract.deleteDocument(getContentResolver(), made[0]) ? "yes" : "NO");
      say("DONE");
    }).start();
  }
  private interface Step { String run() throws Exception; }
  private void step(String name, Step it) {
    String how;
    try { how = it.run(); } catch (Exception | LinkageError e) { how = "FAILED, " + e; }
    say(name + ": " + how);
  }
  private String listed(Uri tree) throws IOException {
    StringBuilder out = new StringBuilder();
    int n = 0;
    try (Cursor c = getContentResolver().query(DocumentsContract.buildChildDocumentsUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree)), COLUMNS, null, null, null)) {
      if (c == null) throw new IOException("the system answered with no list");
      while (c.moveToNext()) if (n++ < 15) out.append("\n    ").append(c.getString(0)).append(Document.MIME_TYPE_DIR.equals(c.getString(1)) ? "/" : "  " + c.getLong(2));
    }
    return n + " entries, the first of them:" + out;
  }
}
