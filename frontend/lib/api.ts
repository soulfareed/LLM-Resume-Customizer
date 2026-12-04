import type {
  CustomizeResult,
  ExportFormat,
  ResumeData,
  SectionName,
  TemplateName,
} from "@/lib/types";

const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(
  /\/+$/,
  "",
);

export class ApiError extends Error {
  status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function readError(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json();
    if (typeof body === "object" && body !== null && "detail" in body) {
      const detail = (body as { detail: unknown }).detail;
      if (typeof detail === "string") return detail;
      if (Array.isArray(detail)) {
        const messages = detail
          .map((item) =>
            typeof item === "object" && item !== null && "msg" in item
              ? String((item as { msg: unknown }).msg)
              : null,
          )
          .filter(Boolean);
        if (messages.length) return messages.join(" ");
      }
    }
  } catch {
    // Fall through to the status-based message.
  }
  return response.status >= 500
    ? "The server ran into a problem. Please try again in a moment."
    : "That request didn't work. Please check your inputs and try again.";
}

function filenameFromHeader(header: string | null): string | null {
  if (!header) return null;
  const encoded = /filename\*=UTF-8''([^;]+)/i.exec(header);
  if (encoded) return decodeURIComponent(encoded[1]);
  const plain = /filename="?([^";]+)"?/i.exec(header);
  return plain ? plain[1] : null;
}

export async function customizeResume(input: {
  jobDescription: string;
  file: File;
  sections: SectionName[];
}): Promise<CustomizeResult> {
  const form = new FormData();
  form.append("job_description", input.jobDescription.trim());
  form.append("resume", input.file);
  form.append("sections", input.sections.join(","));

  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/customize`, {
      method: "POST",
      body: form,
    });
  } catch {
    throw new ApiError(
      0,
      "We couldn't reach the server. Check your connection and make sure the backend is running.",
    );
  }

  if (!response.ok) {
    throw new ApiError(response.status, await readError(response));
  }

  return (await response.json()) as CustomizeResult;
}

export async function exportResume(
  resume: ResumeData,
  format: ExportFormat,
  template: TemplateName,
): Promise<{ blob: Blob; filename: string }> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}/api/export`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ customized_resume: resume, format, template }),
    });
  } catch {
    throw new ApiError(0, "We couldn't reach the server to generate your download.");
  }

  if (!response.ok) {
    throw new ApiError(response.status, await readError(response));
  }

  return {
    blob: await response.blob(),
    filename: filenameFromHeader(response.headers.get("content-disposition")) ?? `Resume.${format}`,
  };
}
