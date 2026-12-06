import { For, Show, createSignal, onSettled } from "solid-js";
import { Button } from "@kobalte/core/button";
import { Card } from "@kobalte/core/card";
import { Dialog } from "@kobalte/core/dialog";
import {
  Select,
  type SelectRootItemComponentProps,
} from "@kobalte/core/select";
import { Tabs } from "@kobalte/core/tabs";
import { TextField } from "@kobalte/core/text-field";

import {
  borrowBook,
  createBook,
  createMember,
  deleteBook,
  deleteMember,
  getBooks,
  getHealth,
  getLoans,
  getMembers,
  getSummary,
  returnBook,
  type Book,
  type Loan,
  type Member,
  type Summary,
} from "./api";

const formatDate = (value: string) =>
  new Date(value).toLocaleDateString(undefined, {
    day: "numeric",
    month: "short",
    year: "numeric",
  });

const errorMessage = (error: unknown) =>
  error instanceof Error ? error.message : "Something went wrong";

function StatCard(props: {
  label: string;
  value: number;
  icon: string;
  tone: string;
}) {
  return (
    <Card class="stat">
      <Card.Content class="stat-content">
        <span class={`stat-icon stat-icon--${props.tone}`} aria-hidden="true">
          <i class={`ph ${props.icon}`} />
        </span>
        <span class="stat-text">
          <strong>{props.value}</strong>
          <span>{props.label}</span>
        </span>
      </Card.Content>
    </Card>
  );
}

function BookOption(props: SelectRootItemComponentProps<Book>) {
  return (
    <Select.Item item={props.item}>
      <Select.ItemLabel>
        {props.item.rawValue.title} — {props.item.rawValue.author}
      </Select.ItemLabel>
      <Select.ItemIndicator>
        <i class="ph ph-check" aria-hidden="true" />
      </Select.ItemIndicator>
    </Select.Item>
  );
}

function MemberOption(props: SelectRootItemComponentProps<Member>) {
  return (
    <Select.Item item={props.item}>
      <Select.ItemLabel>
        {props.item.rawValue.name} ({props.item.rawValue.email})
      </Select.ItemLabel>
      <Select.ItemIndicator>
        <i class="ph ph-check" aria-hidden="true" />
      </Select.ItemIndicator>
    </Select.Item>
  );
}

export default function App() {
  const [books, setBooks] = createSignal<Book[]>([]);
  const [members, setMembers] = createSignal<Member[]>([]);
  const [loans, setLoans] = createSignal<Loan[]>([]);
  const [summary, setSummary] = createSignal<Summary>({
    books: 0,
    members: 0,
    active_loans: 0,
    overdue_loans: 0,
  });
  const [health, setHealth] = createSignal("checking");
  const [error, setError] = createSignal("");
  const [busy, setBusy] = createSignal(false);

  const [bookOpen, setBookOpen] = createSignal(false);
  const [memberOpen, setMemberOpen] = createSignal(false);
  const [loanOpen, setLoanOpen] = createSignal(false);

  const [title, setTitle] = createSignal("");
  const [author, setAuthor] = createSignal("");
  const [isbn, setIsbn] = createSignal("");
  const [genre, setGenre] = createSignal("");

  const [name, setName] = createSignal("");
  const [email, setEmail] = createSignal("");
  const [phone, setPhone] = createSignal("");

  const [selectedBook, setSelectedBook] = createSignal<Book | null>(null);
  const [selectedMember, setSelectedMember] = createSignal<Member | null>(null);
  const [days, setDays] = createSignal("14");

  const availableBooks = () => books().filter((book) => book.available);

  const refresh = async () => {
    try {
      const [nextBooks, nextMembers, nextLoans, nextSummary] = await Promise.all([
        getBooks(),
        getMembers(),
        getLoans(),
        getSummary(),
      ]);
      setBooks(nextBooks);
      setMembers(nextMembers);
      setLoans(nextLoans);
      setSummary(nextSummary);
      setError("");
    } catch (cause) {
      setError(errorMessage(cause));
    }
  };

  const checkHealth = async () => {
    try {
      const result = await getHealth();
      setHealth(result.status === "ok" ? "online" : result.status);
    } catch {
      setHealth("offline");
    }
  };

  onSettled(() => {
    void refresh();
    void checkHealth();
  });

  const run = async (action: () => Promise<unknown>) => {
    setBusy(true);
    try {
      await action();
      await refresh();
      setError("");
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  };

  const submitBook = (event: SubmitEvent) => {
    event.preventDefault();
    if (!title().trim() || !author().trim()) return;
    void run(async () => {
      await createBook({
        title: title().trim(),
        author: author().trim(),
        isbn: isbn().trim() || undefined,
        genre: genre().trim() || undefined,
      });
      setTitle("");
      setAuthor("");
      setIsbn("");
      setGenre("");
      setBookOpen(false);
    });
  };

  const submitMember = (event: SubmitEvent) => {
    event.preventDefault();
    if (!name().trim() || !email().trim()) return;
    void run(async () => {
      await createMember({
        name: name().trim(),
        email: email().trim(),
        phone: phone().trim() || undefined,
      });
      setName("");
      setEmail("");
      setPhone("");
      setMemberOpen(false);
    });
  };

  const submitLoan = (event: SubmitEvent) => {
    event.preventDefault();
    const book = selectedBook();
    const member = selectedMember();
    if (!book || !member) return;
    void run(async () => {
      await borrowBook({
        book_id: book.id,
        member_id: member.id,
        days: Number(days()),
      });
      setSelectedBook(null);
      setSelectedMember(null);
      setDays("14");
      setLoanOpen(false);
    });
  };

  return (
    <main class="shell">
      <header class="header">
        <div class="brand">
          <span class="brand-mark" aria-hidden="true">
            <i class="ph-bold ph-books" />
          </span>
          <div>
            <p class="eyebrow">Library Loan Management</p>
            <h1>Overview</h1>
          </div>
        </div>
        <Button class="status" onClick={() => void checkHealth()}>
          <span class={`dot dot--${health()}`} />
          API {health()}
        </Button>
      </header>

      <Show when={error()}>
        {(message) => (
          <p class="error" role="alert">
            <i class="ph ph-warning" aria-hidden="true" /> {message()}
          </p>
        )}
      </Show>

      <section class="stats" aria-label="Library summary">
        <StatCard label="Books" value={summary().books} icon="ph-book-open" tone="blue" />
        <StatCard label="Members" value={summary().members} icon="ph-users-three" tone="violet" />
        <StatCard label="On loan" value={summary().active_loans} icon="ph-clock" tone="amber" />
        <StatCard label="Overdue" value={summary().overdue_loans} icon="ph-warning" tone="red" />
      </section>

      <Tabs defaultValue="books" class="tabs">
        <Tabs.List class="tab-list" aria-label="Library sections">
          <Tabs.Trigger class="tab-trigger" value="books">
            <i class="ph ph-book-open" aria-hidden="true" /> Books
          </Tabs.Trigger>
          <Tabs.Trigger class="tab-trigger" value="members">
            <i class="ph ph-users-three" aria-hidden="true" /> Members
          </Tabs.Trigger>
          <Tabs.Trigger class="tab-trigger" value="loans">
            <i class="ph ph-arrow-counter-clockwise" aria-hidden="true" /> Loans
          </Tabs.Trigger>
        </Tabs.List>

        <Tabs.Content value="books" class="panel">
          <div class="panel-head">
            <div>
              <h2>Catalogue</h2>
              <p>Every title in the library and whether it can be borrowed.</p>
            </div>
            <Dialog open={bookOpen()} onOpenChange={setBookOpen}>
              <Dialog.Trigger as="button" class="btn btn--primary">
                <i class="ph-bold ph-plus" aria-hidden="true" /> Add book
              </Dialog.Trigger>
              <Dialog.Portal>
                <Dialog.Overlay class="dialog-overlay" />
                <Dialog.Content class="dialog">
                  <Dialog.Title class="dialog-title">Add a book</Dialog.Title>
                  <Dialog.Description class="dialog-description">
                    New titles are available to borrow immediately.
                  </Dialog.Description>
                  <form onSubmit={submitBook}>
                    <TextField value={title()} onChange={setTitle} required>
                      <TextField.Label>Title</TextField.Label>
                      <TextField.Input placeholder="e.g. The Hobbit" />
                    </TextField>
                    <TextField value={author()} onChange={setAuthor} required>
                      <TextField.Label>Author</TextField.Label>
                      <TextField.Input placeholder="e.g. J.R.R. Tolkien" />
                    </TextField>
                    <TextField value={isbn()} onChange={setIsbn}>
                      <TextField.Label>ISBN (optional)</TextField.Label>
                      <TextField.Input placeholder="9780261103344" />
                    </TextField>
                    <TextField value={genre()} onChange={setGenre}>
                      <TextField.Label>Genre (optional)</TextField.Label>
                      <TextField.Input placeholder="Fantasy" />
                    </TextField>
                    <div class="dialog-actions">
                      <Button type="submit" class="btn btn--primary" disabled={busy()}>
                        {busy() ? "Saving…" : "Add book"}
                      </Button>
                      <Dialog.CloseButton as="button" class="btn btn--ghost">
                        Cancel
                      </Dialog.CloseButton>
                    </div>
                  </form>
                </Dialog.Content>
              </Dialog.Portal>
            </Dialog>
          </div>

          <Show
            when={books().length > 0}
            fallback={<p class="empty">No books yet. Add one above.</p>}
          >
            <ul class="cards">
              <For each={books()}>
                {(book) => (
                  <li>
                    <Card class="record">
                      <Card.Content class="record-content">
                        <div class="record-icon" aria-hidden="true">
                          <i class="ph ph-book" />
                        </div>
                        <div class="record-main">
                          <strong>{book.title}</strong>
                          <span>{book.author}</span>
                          <small>
                            {book.genre ?? "Uncategorised"}
                            <Show when={book.isbn}> · {book.isbn}</Show>
                          </small>
                        </div>
                        <div class="record-side">
                          <span class={`badge ${book.available ? "badge--green" : "badge--amber"}`}>
                            {book.available ? "Available" : "On loan"}
                          </span>
                          <Button
                            class="icon-btn"
                            aria-label={`Remove ${book.title}`}
                            onClick={() => void run(() => deleteBook(book.id))}
                          >
                            <i class="ph ph-trash" aria-hidden="true" />
                          </Button>
                        </div>
                      </Card.Content>
                    </Card>
                  </li>
                )}
              </For>
            </ul>
          </Show>
        </Tabs.Content>

        <Tabs.Content value="members" class="panel">
          <div class="panel-head">
            <div>
              <h2>Members</h2>
              <p>People registered to borrow from the library.</p>
            </div>
            <Dialog open={memberOpen()} onOpenChange={setMemberOpen}>
              <Dialog.Trigger as="button" class="btn btn--primary">
                <i class="ph-bold ph-plus" aria-hidden="true" /> Add member
              </Dialog.Trigger>
              <Dialog.Portal>
                <Dialog.Overlay class="dialog-overlay" />
                <Dialog.Content class="dialog">
                  <Dialog.Title class="dialog-title">Register a member</Dialog.Title>
                  <Dialog.Description class="dialog-description">
                    Members can borrow up to three books at a time.
                  </Dialog.Description>
                  <form onSubmit={submitMember}>
                    <TextField value={name()} onChange={setName} required>
                      <TextField.Label>Name</TextField.Label>
                      <TextField.Input placeholder="e.g. Ada Lovelace" />
                    </TextField>
                    <TextField value={email()} onChange={setEmail} required>
                      <TextField.Label>Email</TextField.Label>
                      <TextField.Input type="email" placeholder="ada@example.com" />
                    </TextField>
                    <TextField value={phone()} onChange={setPhone}>
                      <TextField.Label>Phone (optional)</TextField.Label>
                      <TextField.Input placeholder="020 7946 0958" />
                    </TextField>
                    <div class="dialog-actions">
                      <Button type="submit" class="btn btn--primary" disabled={busy()}>
                        {busy() ? "Saving…" : "Add member"}
                      </Button>
                      <Dialog.CloseButton as="button" class="btn btn--ghost">
                        Cancel
                      </Dialog.CloseButton>
                    </div>
                  </form>
                </Dialog.Content>
              </Dialog.Portal>
            </Dialog>
          </div>

          <Show
            when={members().length > 0}
            fallback={<p class="empty">No members yet. Register one above.</p>}
          >
            <ul class="cards">
              <For each={members()}>
                {(member) => (
                  <li>
                    <Card class="record">
                      <Card.Content class="record-content">
                        <div class="record-icon" aria-hidden="true">
                          <i class="ph ph-user" />
                        </div>
                        <div class="record-main">
                          <strong>{member.name}</strong>
                          <span>{member.email}</span>
                          <small>
                            Joined {formatDate(member.joined_at)}
                            <Show when={member.phone}> · {member.phone}</Show>
                          </small>
                        </div>
                        <div class="record-side">
                          <span class={`badge ${member.active_loans ? "badge--amber" : "badge--slate"}`}>
                            {member.active_loans} on loan
                          </span>
                          <Button
                            class="icon-btn"
                            aria-label={`Remove ${member.name}`}
                            onClick={() => void run(() => deleteMember(member.id))}
                          >
                            <i class="ph ph-trash" aria-hidden="true" />
                          </Button>
                        </div>
                      </Card.Content>
                    </Card>
                  </li>
                )}
              </For>
            </ul>
          </Show>
        </Tabs.Content>

        <Tabs.Content value="loans" class="panel">
          <div class="panel-head">
            <div>
              <h2>Loans</h2>
              <p>Active borrows, due dates and overdue books.</p>
            </div>
            <Dialog open={loanOpen()} onOpenChange={setLoanOpen}>
              <Dialog.Trigger as="button" class="btn btn--primary">
                <i class="ph-bold ph-plus" aria-hidden="true" /> Borrow a book
              </Dialog.Trigger>
              <Dialog.Portal>
                <Dialog.Overlay class="dialog-overlay" />
                <Dialog.Content class="dialog">
                  <Dialog.Title class="dialog-title">Borrow a book</Dialog.Title>
                  <Dialog.Description class="dialog-description">
                    Pick an available title and a registered member.
                  </Dialog.Description>
                  <form onSubmit={submitLoan}>
                    <div class="field">
                      <span>Book</span>
                      <Select
                        options={availableBooks()}
                        optionValue="id"
                        optionTextValue="title"
                        itemComponent={BookOption}
                        value={selectedBook()}
                        onChange={setSelectedBook}
                        placeholder="Choose an available book"
                      >
                        <Select.Trigger class="select-trigger">
                          <Select.Value />
                          <Select.Icon>
                            <i class="ph ph-caret-down" aria-hidden="true" />
                          </Select.Icon>
                        </Select.Trigger>
                        <Select.Portal>
                          <Select.Content class="select-content">
                            <Select.Listbox class="select-listbox" />
                          </Select.Content>
                        </Select.Portal>
                      </Select>
                    </div>
                    <div class="field">
                      <span>Member</span>
                      <Select
                        options={members()}
                        optionValue="id"
                        optionTextValue="name"
                        itemComponent={MemberOption}
                        value={selectedMember()}
                        onChange={setSelectedMember}
                        placeholder="Choose a member"
                      >
                        <Select.Trigger class="select-trigger">
                          <Select.Value />
                          <Select.Icon>
                            <i class="ph ph-caret-down" aria-hidden="true" />
                          </Select.Icon>
                        </Select.Trigger>
                        <Select.Portal>
                          <Select.Content class="select-content">
                            <Select.Listbox class="select-listbox" />
                          </Select.Content>
                        </Select.Portal>
                      </Select>
                    </div>
                    <TextField value={days()} onChange={setDays} required>
                      <TextField.Label>Loan period (days, 1–90)</TextField.Label>
                      <TextField.Input type="number" min="1" max="90" />
                    </TextField>
                    <div class="dialog-actions">
                      <Button type="submit" class="btn btn--primary" disabled={busy()}>
                        {busy() ? "Saving…" : "Borrow book"}
                      </Button>
                      <Dialog.CloseButton as="button" class="btn btn--ghost">
                        Cancel
                      </Dialog.CloseButton>
                    </div>
                  </form>
                </Dialog.Content>
              </Dialog.Portal>
            </Dialog>
          </div>

          <Show
            when={loans().length > 0}
            fallback={<p class="empty">No loans yet. Borrow a book above.</p>}
          >
            <ul class="cards">
              <For each={loans()}>
                {(loan) => (
                  <li>
                    <Card class="record">
                      <Card.Content class="record-content">
                        <div class="record-icon" aria-hidden="true">
                          <i class="ph ph-book-open" />
                        </div>
                        <div class="record-main">
                          <strong>{loan.book.title}</strong>
                          <span>{loan.member.name}</span>
                          <small>
                            Due {formatDate(loan.due_at)} · borrowed {formatDate(loan.borrowed_at)}
                          </small>
                        </div>
                        <div class="record-side">
                          <span class={`badge badge--${loan.status}`}>
                            {loan.status}
                          </span>
                          <Show when={loan.status !== "returned"}>
                            <Button
                              class="btn btn--small"
                              onClick={() => void run(() => returnBook(loan.id))}
                            >
                              <i class="ph ph-check" aria-hidden="true" /> Return
                            </Button>
                          </Show>
                        </div>
                      </Card.Content>
                    </Card>
                  </li>
                )}
              </For>
            </ul>
          </Show>
        </Tabs.Content>
      </Tabs>
    </main>
  );
}
