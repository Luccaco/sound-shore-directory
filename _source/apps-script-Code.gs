/**
 * Sound Shore Directory – form handler
 * Receives "Add your business" form submissions from directory.soundshoredispatch.com,
 * emails them to the owner, logs each one to a Google Sheet and saves photos to Drive.
 */
const TO = "soundshoredispatch@gmail.com";
const SHEET_NAME = "Sound Shore Directory – form submissions";
const FOLDER_NAME = "Sound Shore Directory – submitted photos";
const LABELS = {
  intent: "Request", plan: "Plan", name: "Business name", category: "Category", town: "Town",
  address: "Street address", phone: "Phone", website: "Website", email: "Contact email", notes: "Notes"
};
const INTENT_TEXT = { new: "New free listing", update: "Listing update / claim", featured: "Featured listing request" };

function doPost(e) {
  try {
    const d = JSON.parse(e.postData.contents);
    if (d.company_fax) return out({ ok: true });                       // spam trap
    const f = {};
    Object.keys(LABELS).forEach(k => f[k] = String(d[k] || "").slice(0, k === "notes" ? 3000 : 300).trim());
    if (!INTENT_TEXT[f.intent]) f.intent = "new";
    if (f.intent !== "featured") f.plan = "";
    const missing = ["name", "category", "town", "address", "phone", "email"].filter(k => !f[k]);
    if (missing.length || !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(f.email)) return out({ ok: false, error: "missing fields" });

    // photos -> Drive (featured only, max 3, 5 MB each)
    const blobs = [], links = [];
    if (f.intent === "featured" && Array.isArray(d.photos)) {
      const folder = getFolder_();
      d.photos.slice(0, 3).forEach((p, i) => {
        if (!/^image\/(jpeg|png|webp)$/.test(p.type || "")) return;
        const bytes = Utilities.base64Decode(String(p.data || ""));
        if (bytes.length > 5 * 1024 * 1024) return;
        const blob = Utilities.newBlob(bytes, p.type, (f.name + " " + (i + 1) + " - " + (p.name || "photo")).slice(0, 120));
        blobs.push(blob);
        links.push(folder.createFile(blob).getUrl());
      });
    }

    const reqText = INTENT_TEXT[f.intent] + (f.plan ? " (" + f.plan + ")" : "");
    const subject = reqText + ": " + f.name;
    const rows = Object.keys(LABELS).filter(k => f[k]).map(k => {
      const v = k === "intent" ? reqText : f[k];
      return "<tr><td style='padding:6px 12px 6px 0;color:#555;vertical-align:top'>" + LABELS[k] +
        "</td><td style='padding:6px 0'><b>" + esc_(v).replace(/\n/g, "<br>") + "</b></td></tr>";
    }).join("");
    const photoHtml = links.length ? "<p>Photos (" + links.length + ", also attached): " +
      links.map((u, i) => "<a href='" + u + "'>photo " + (i + 1) + "</a>").join(", ") + "</p>" : "";
    MailApp.sendEmail({
      to: TO, subject: subject, replyTo: f.email, name: "Sound Shore Directory",
      htmlBody: "<div style='font-family:Helvetica,Arial,sans-serif;font-size:15px'><h2 style='margin:0 0 12px'>" +
        esc_(subject) + "</h2><table>" + rows + "</table>" + photoHtml +
        "<p style='color:#777;font-size:13px'>Sent from the form on directory.soundshoredispatch.com. Reply to this email to answer " +
        esc_(f.email) + ".</p></div>",
      attachments: blobs
    });

    getSheet_().appendRow([new Date(), reqText, f.name, f.category, f.town, f.address, f.phone, f.website, f.email, f.notes, links.join("\n")]);
    return out({ ok: true });
  } catch (err) {
    console.error(err);
    return out({ ok: false, error: "server error" });
  }
}

function doGet() { return out({ ok: true, service: "Sound Shore Directory form" }); }

function out(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
function esc_(s) { return String(s).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }

function getSheet_() {
  const props = PropertiesService.getScriptProperties();
  let id = props.getProperty("SHEET_ID"), ss;
  if (id) { try { ss = SpreadsheetApp.openById(id); } catch (e) { ss = null; } }
  if (!ss) {
    ss = SpreadsheetApp.create(SHEET_NAME);
    ss.getSheets()[0].appendRow(["Received", "Request", "Business", "Category", "Town", "Address", "Phone", "Website", "Email", "Notes", "Photos"]);
    ss.getSheets()[0].setFrozenRows(1);
    props.setProperty("SHEET_ID", ss.getId());
  }
  return ss.getSheets()[0];
}

function getFolder_() {
  const props = PropertiesService.getScriptProperties();
  const id = props.getProperty("FOLDER_ID");
  if (id) { try { return DriveApp.getFolderById(id); } catch (e) {} }
  const folder = DriveApp.createFolder(FOLDER_NAME);
  props.setProperty("FOLDER_ID", folder.getId());
  return folder;
}

/** Run once from the editor to grant permissions and create the Sheet + test email. */
function setup() {
  getSheet_(); getFolder_();
  MailApp.sendEmail(TO, "Sound Shore Directory form is connected", "Form submissions from directory.soundshoredispatch.com will arrive here.");
}
