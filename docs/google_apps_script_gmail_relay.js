// 100% Free Gmail HTTPS Relay for Render Free Tier (port 443 — never blocked!)
// Setup (60 seconds):
// 1. Open https://script.google.com/ (signed into amktnk@gmail.com) -> New Project
// 2. Delete default code, paste this file, press Ctrl+S
// 3. Click Deploy -> New deployment -> Type: Web app
//    - Execute as: Me (amktnk@gmail.com)
//    - Who has access: Anyone
// 4. Click Deploy -> Authorize access -> Copy the Web App URL (https://script.google.com/macros/s/.../exec)
// 5. Paste that URL into Render Environment as EMAIL_WEBHOOK_URL

function doPost(e) {
  try {
    var data = JSON.parse(e.postData.contents);
    MailApp.sendEmail({
      to: data.to,
      subject: data.subject || "AIM COMPUTERS — Alex AI Voice Call",
      body: data.body || "",
      htmlBody: data.htmlBody || data.body || "",
      name: data.fromName || "AIM COMPUTERS — Alex AI Assistant"
    });
    return ContentService
      .createTextOutput(JSON.stringify({ ok: true }))
      .setMimeType(ContentService.MimeType.JSON);
  } catch (err) {
    return ContentService
      .createTextOutput(JSON.stringify({ ok: false, error: String(err) }))
      .setMimeType(ContentService.MimeType.JSON);
  }
}
