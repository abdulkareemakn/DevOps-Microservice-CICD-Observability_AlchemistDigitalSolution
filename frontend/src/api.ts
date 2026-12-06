export interface Book {
  id: number;
  title: string;
  author: string;
  isbn: string | null;
  genre: string | null;
  created_at: string;
  available: boolean;
}

export interface Member {
  id: number;
  name: string;
  email: string;
  phone: string | null;
  joined_at: string;
  active_loans: number;
}

export interface Loan {
  id: number;
  book_id: number;
  member_id: number;
  borrowed_at: string;
  due_at: string;
  returned_at: string | null;
  book: Book;
  member: Member;
  status: "active" | "overdue" | "returned";
}

export interface Summary {
  books: number;
  members: number;
  active_loans: number;
  overdue_loans: number;
}

export interface Health {
  status: "ok" | "degraded" | "down";
  version: string;
  uptime_seconds: number;
  memory_rss_bytes: number | null;
  checks: { database: string; redis: string };
}

export interface BookPayload {
  title: string;
  author: string;
  isbn?: string;
  genre?: string;
}

export interface MemberPayload {
  name: string;
  email: string;
  phone?: string;
}

export interface LoanPayload {
  book_id: number;
  member_id: number;
  days: number;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });

  if (!response.ok) {
    let message = `${response.status} ${response.statusText}`;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) message = body.detail;
    } catch {
      // Keep the HTTP status message when the body is not JSON.
    }
    throw new Error(message);
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

// Relative URLs: Nginx serves the SPA and proxies /api to the backend on the
// same origin. Vite's dev server proxies /api to localhost:8000.
export const getHealth = () => request<Health>("/api/health");
export const getSummary = () => request<Summary>("/api/summary");

export const getBooks = () => request<Book[]>("/api/books");
export const createBook = (payload: BookPayload) =>
  request<Book>("/api/books", { method: "POST", body: JSON.stringify(payload) });
export const deleteBook = (id: number) =>
  request<void>(`/api/books/${id}`, { method: "DELETE" });

export const getMembers = () => request<Member[]>("/api/members");
export const createMember = (payload: MemberPayload) =>
  request<Member>("/api/members", {
    method: "POST",
    body: JSON.stringify(payload),
  });
export const deleteMember = (id: number) =>
  request<void>(`/api/members/${id}`, { method: "DELETE" });

export const getLoans = (status?: "active" | "overdue" | "returned") =>
  request<Loan[]>(`/api/loans${status ? `?status=${status}` : ""}`);
export const borrowBook = (payload: LoanPayload) =>
  request<Loan>("/api/loans", {
    method: "POST",
    body: JSON.stringify(payload),
  });
export const returnBook = (id: number) =>
  request<Loan>(`/api/loans/${id}/return`, { method: "POST" });
