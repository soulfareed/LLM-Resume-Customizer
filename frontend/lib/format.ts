export const MAX_FILE_BYTES = 5 * 1024 * 1024;
export const MIN_JD_CHARS = 100;

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function validateResumeFile(file: File): string | null {
  const extension = file.name.split(".").pop()?.toLowerCase();
  if (extension !== "pdf" && extension !== "docx") {
    return "Unsupported file type. Please upload a PDF or DOCX file.";
  }
  if (file.size === 0) {
    return "That file is empty. Please choose another resume.";
  }
  if (file.size > MAX_FILE_BYTES) {
    return "Your file is larger than 5 MB. Please upload a smaller file.";
  }
  return null;
}

export function scoreBand(score: number): { label: string; note: string } {
  if (score >= 90) return { label: "Exceptional fit", note: "Very strong alignment with this role." };
  if (score >= 75) return { label: "Strong fit", note: "A convincing match on the key requirements." };
  if (score >= 60) return { label: "Moderate fit", note: "Solid overlap, with some gaps to address." };
  if (score >= 40) return { label: "Partial fit", note: "Some relevant strengths; the gaps are meaningful." };
  return { label: "Weak fit", note: "This role calls for experience the resume doesn't show yet." };
}

export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1_000);
}
