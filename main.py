#!/usr/bin/env python3
"""Аптека «Мир Птиц» — заказы и продукция (tkinter + SQLite)."""

import hashlib
import sqlite3
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk

DB = Path(__file__).with_name("pharmacy.db")


def hp(p: str) -> str:
    return hashlib.sha256(p.encode()).hexdigest()


def db() -> sqlite3.Connection:
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    return c


def init_db() -> None:
  with db() as c:
    c.executescript("""
      CREATE TABLE IF NOT EXISTS roles(id INTEGER PRIMARY KEY, name TEXT UNIQUE);
      CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY, login TEXT UNIQUE, password_hash TEXT, fio TEXT, role_id INTEGER,
        FOREIGN KEY(role_id) REFERENCES roles(id));
      CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY, name TEXT, description TEXT, price REAL, stock INTEGER, photo TEXT);
      CREATE TABLE IF NOT EXISTS orders(
        id INTEGER PRIMARY KEY, user_id INTEGER, created_at TEXT, status TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id));
      CREATE TABLE IF NOT EXISTS order_items(
        id INTEGER PRIMARY KEY, order_id INTEGER, product_id INTEGER, qty INTEGER, price REAL,
        FOREIGN KEY(order_id) REFERENCES orders(id), FOREIGN KEY(product_id) REFERENCES products(id));
    """)
    if not c.execute("SELECT 1 FROM roles").fetchone():
      c.executemany("INSERT INTO roles(name) VALUES(?)", [("guest",), ("user",), ("manager",), ("admin",)])
      rid = {r["name"]: r["id"] for r in c.execute("SELECT id,name FROM roles")}
      c.executemany(
        "INSERT INTO users(login,password_hash,fio,role_id) VALUES(?,?,?,?)",
        [("user", hp("user"), "Иванов Иван Иванович", rid["user"]),
         ("manager", hp("manager"), "Петрова Анна Сергеевна", rid["manager"]),
         ("admin", hp("admin"), "Сидоров Алексей Петрович", rid["admin"])],
      )
      c.executemany(
        "INSERT INTO products(name,description,price,stock,photo) VALUES(?,?,?,?,?)",
        [("Аспирин", "Обезболивающее", 120.0, 50, ""),
         ("Витамин C", "Иммунитет", 250.0, 30, ""),
         ("Нурофен", "Жаропонижающее", 310.0, 20, "")],
      )
    c.commit()


class App(tk.Tk):
  def __init__(self) -> None:
    super().__init__()
    self.title("Аптека «Мир Птиц»")
    self.geometry("900x560")
    self.user = None
    self.cart: dict[int, int] = {}
    self._icon()
    self.show_menu()

  def _icon(self) -> None:
    try:
      ico = Path(__file__).with_name("icon.gif")
      if not ico.exists():
        ico.write_bytes(
          b"GIF89a\x10\x00\x10\x00\x80\x00\x00\x00\x80\x00\xff\xff\xff\x00\x00\x00!\xf9\x04\x01\x00\x00\x00\x00"
          b",\x00\x00\x00\x00\x10\x00\x10\x00\x00\x02\x16\x8c\x0f\xa9\xcb\xed\x0f\xa3\x9c\xb4\xda\x8b\xb3\xde\xdc"
          b"\x03\x00\x00;"
        )
      self._img = tk.PhotoImage(file=str(ico))
      self.iconphoto(True, self._img)
    except tk.TclError:
      pass

  def clear(self) -> None:
    for w in self.winfo_children():
      w.destroy()

  def role(self) -> str:
    return self.user["role"] if self.user else "guest"

  def can_manage_products(self) -> bool:
    return self.role() in ("manager", "admin")

  def can_manage_users(self) -> bool:
    return self.role() == "admin"

  def show_menu(self) -> None:
    self.clear()
    f = ttk.Frame(self, padding=20)
    f.pack(fill="both", expand=True)
    ttk.Label(f, text="Главное меню", font=("", 16, "bold")).pack(pady=10)
    if self.user:
      ttk.Label(f, text=f"ФИО: {self.user['fio']}  |  Роль: {self.user['role']}").pack(pady=5)
    for txt, cmd in [
      ("Каталог продукции", self.show_catalog),
      ("Корзина", self.show_cart),
      ("Мои заказы", self.show_orders),
      ("Управление товарами", self.show_products_admin),
      ("Управление заказами", self.show_orders_admin),
      ("Пользователи", self.show_users_admin),
      ("Войти", self.show_login),
      ("Выйти", self.logout),
    ]:
      if txt == "Корзина" and self.role() == "guest":
        continue
      if txt in ("Управление товарами",) and not self.can_manage_products():
        continue
      if txt in ("Управление заказами",) and not self.can_manage_products():
        continue
      if txt == "Пользователи" and not self.can_manage_users():
        continue
      if txt == "Войти" and self.user:
        continue
      if txt == "Выйти" and not self.user:
        continue
      ttk.Button(f, text=txt, command=cmd, width=30).pack(pady=3)

  def show_login(self) -> None:
    w = tk.Toplevel(self)
    w.title("Авторизация")
    w.grab_set()
    ttk.Label(w, text="Логин").grid(row=0, column=0, padx=8, pady=6)
    ttk.Label(w, text="Пароль").grid(row=1, column=0, padx=8, pady=6)
    login_e, pass_e = ttk.Entry(w, width=28), ttk.Entry(w, width=28, show="*")
    login_e.grid(row=0, column=1, padx=8, pady=6)
    pass_e.grid(row=1, column=1, padx=8, pady=6)

    def ok() -> None:
      with db() as c:
        u = c.execute(
          "SELECT u.id,u.login,u.fio,r.name role FROM users u JOIN roles r ON r.id=u.role_id "
          "WHERE u.login=? AND u.password_hash=?",
          (login_e.get().strip(), hp(pass_e.get())),
        ).fetchone()
      if not u:
        messagebox.showerror("Ошибка", "Неверный логин или пароль", parent=w)
        return
      self.user = dict(u)
      self.cart.clear()
      w.destroy()
      self.show_menu()

    ttk.Button(w, text="Войти", command=ok).grid(row=2, column=0, columnspan=2, pady=10)

  def logout(self) -> None:
    self.user, self.cart = None, {}
    self.show_menu()

  def _search_products(self, q: str) -> list[sqlite3.Row]:
    q = f"%{q.strip()}%"
    with db() as c:
      return c.execute(
        "SELECT * FROM products WHERE name LIKE ? OR description LIKE ? ORDER BY name",
        (q, q),
      ).fetchall()

  def show_catalog(self) -> None:
    self.clear()
    top = ttk.Frame(self, padding=8)
    top.pack(fill="x")
    ttk.Label(top, text="Каталог").pack(side="left")
    s = ttk.Entry(top, width=30)
    s.pack(side="left", padx=8)
    ttk.Button(top, text="Поиск", command=lambda: self._fill_products(tree, s.get())).pack(side="left")
    ttk.Button(top, text="Назад", command=self.show_menu).pack(side="right")
    tree = ttk.Treeview(self, columns=("id", "name", "price", "stock"), show="headings")
    for c, t in zip(("id", "name", "price", "stock"), ("ID", "Название", "Цена", "Остаток")):
      tree.heading(c, text=t)
      tree.column(c, width=120 if c != "name" else 260)
    tree.pack(fill="both", expand=True, padx=8, pady=8)
    tree.bind("<Double-1>", lambda e: self.open_card(tree))
    self._fill_products(tree, "")

  def _fill_products(self, tree: ttk.Treeview, q: str) -> None:
    tree.delete(*tree.get_children())
    for p in self._search_products(q):
      tree.insert("", "end", values=(p["id"], p["name"], p["price"], p["stock"]))

  def open_card(self, tree: ttk.Treeview) -> None:
    sel = tree.selection()
    if not sel:
      return
    pid = int(tree.item(sel[0])["values"][0])
    with db() as c:
      p = c.execute("SELECT * FROM products WHERE id=?", (pid,)).fetchone()
    if not p:
      return
    w = tk.Toplevel(self)
    w.title(p["name"])
    w.grab_set()
    ttk.Label(w, text=p["name"], font=("", 14, "bold")).pack(padx=12, pady=8)
    ttk.Label(w, text=p["description"], wraplength=360).pack(padx=12, pady=4)
    ttk.Label(w, text=f"Цена: {p['price']} руб.  |  В наличии: {p['stock']}").pack(padx=12, pady=4)
    if self.role() != "guest":
      qty = tk.IntVar(value=self.cart.get(pid, 1))
      ttk.Label(w, text="Количество:").pack()
      ttk.Spinbox(w, from_=1, to=max(1, p["stock"]), textvariable=qty, width=8).pack(pady=4)

      def add() -> None:
        n = max(1, min(int(qty.get()), p["stock"]))
        self.cart[pid] = n
        messagebox.showinfo("Корзина", f"Добавлено: {p['name']} x{n}", parent=w)

      def remove() -> None:
        self.cart.pop(pid, None)
        messagebox.showinfo("Корзина", "Удалено из корзины", parent=w)

      ttk.Button(w, text="В корзину", command=add).pack(pady=4)
      ttk.Button(w, text="Убрать из корзины", command=remove).pack(pady=4)
    ttk.Button(w, text="Закрыть", command=w.destroy).pack(pady=8)

  def show_cart(self) -> None:
    self.clear()
    ttk.Label(self, text="Корзина", font=("", 14, "bold")).pack(pady=8)
    tree = ttk.Treeview(self, columns=("name", "qty", "price", "sum"), show="headings")
    for c, t in zip(tree["columns"], ("Товар", "Кол-во", "Цена", "Сумма")):
      tree.heading(c, text=t)
      tree.column(c, width=180)
    tree.pack(fill="both", expand=True, padx=8, pady=8)
    total = 0.0
    with db() as c:
      for pid, qty in self.cart.items():
        p = c.execute("SELECT name,price FROM products WHERE id=?", (pid,)).fetchone()
        if p:
          s = p["price"] * qty
          total += s
          tree.insert("", "end", values=(p["name"], qty, p["price"], s))
    ttk.Label(self, text=f"Итого: {total:.2f} руб.").pack()

    def checkout() -> None:
      if not self.cart:
        messagebox.showwarning("Корзина", "Корзина пуста")
        return
      with db() as c:
        for pid, qty in self.cart.items():
          st = c.execute("SELECT stock FROM products WHERE id=?", (pid,)).fetchone()
          if not st or st["stock"] < qty:
            messagebox.showerror("Ошибка", "Недостаточно товара на складе")
            return
        c.execute(
          "INSERT INTO orders(user_id,created_at,status) VALUES(?,?,?)",
          (self.user["id"], datetime.now().strftime("%Y-%m-%d %H:%M"), "новый"),
        )
        oid = c.execute("SELECT last_insert_rowid()").fetchone()[0]
        for pid, qty in self.cart.items():
          pr = c.execute("SELECT price FROM products WHERE id=?", (pid,)).fetchone()["price"]
          c.execute(
            "INSERT INTO order_items(order_id,product_id,qty,price) VALUES(?,?,?,?)",
            (oid, pid, qty, pr),
          )
          c.execute("UPDATE products SET stock=stock-? WHERE id=?", (qty, pid))
        c.commit()
      self.cart.clear()
      messagebox.showinfo("Заказ", f"Заказ №{oid} оформлен")
      self.show_menu()

    bf = ttk.Frame(self)
    bf.pack(pady=8)
    ttk.Button(bf, text="Оформить заказ", command=checkout).pack(side="left", padx=6)
    ttk.Button(bf, text="Назад", command=self.show_menu).pack(side="left", padx=6)

  def show_orders(self) -> None:
    self.clear()
    ttk.Label(self, text="Мои заказы", font=("", 14, "bold")).pack(pady=8)
    tree = ttk.Treeview(self, columns=("id", "date", "status", "sum"), show="headings")
    for c, t in zip(tree["columns"], ("№", "Дата", "Статус", "Сумма")):
      tree.heading(c, text=t)
    tree.pack(fill="both", expand=True, padx=8, pady=8)
    q = "SELECT o.id,o.created_at,o.status,COALESCE(SUM(i.qty*i.price),0) s FROM orders o " \
        "LEFT JOIN order_items i ON i.order_id=o.id "
    args: tuple = ()
    if self.role() == "user":
      q += "WHERE o.user_id=? "
      args = (self.user["id"],)
    q += "GROUP BY o.id ORDER BY o.id DESC"
    with db() as c:
      for r in c.execute(q, args):
        tree.insert("", "end", values=(r["id"], r["created_at"], r["status"], f"{r['s']:.2f}"))
    ttk.Button(self, text="Назад", command=self.show_menu).pack(pady=8)

  def show_products_admin(self) -> None:
    self.clear()
    ttk.Label(self, text="Управление товарами", font=("", 14, "bold")).pack(pady=8)
    tree = ttk.Treeview(self, columns=("id", "name", "price", "stock"), show="headings")
    for c, t in zip(tree["columns"], ("ID", "Название", "Цена", "Остаток")):
      tree.heading(c, text=t)
    tree.pack(fill="both", expand=True, padx=8, pady=8)
    with db() as c:
      for p in c.execute("SELECT id,name,price,stock FROM products"):
        tree.insert("", "end", values=tuple(p))

    def form(title: str, vals: tuple | None = None) -> tuple[str, str, float, int] | None:
      w = tk.Toplevel(self)
      w.title(title)
      w.grab_set()
      fields = [("Название", ""), ("Описание", ""), ("Цена", "0"), ("Остаток", "0")]
      es = []
      for i, (lbl, d) in enumerate(fields):
        ttk.Label(w, text=lbl).grid(row=i, column=0, padx=6, pady=4)
        e = ttk.Entry(w, width=32)
        e.grid(row=i, column=1, padx=6, pady=4)
        if vals:
          e.insert(0, str(vals[i]))
        es.append(e)
      out: list = []

      def ok() -> None:
        try:
          out.extend([es[0].get(), es[1].get(), float(es[2].get()), int(es[3].get())])
          w.destroy()
        except ValueError:
          messagebox.showerror("Ошибка", "Некорректные данные", parent=w)

      ttk.Button(w, text="Сохранить", command=ok).grid(row=4, column=0, columnspan=2, pady=8)
      w.wait_window()
      return tuple(out) if len(out) == 4 else None

    def add() -> None:
      d = form("Добавить товар")
      if d:
        with db() as c:
          c.execute("INSERT INTO products(name,description,price,stock,photo) VALUES(?,?,?,?,?)", (*d, ""))
          c.commit()
        self.show_products_admin()

    def edit() -> None:
      if not tree.selection():
        return
      pid = tree.item(tree.selection()[0])["values"][0]
      with db() as c:
        p = c.execute("SELECT name,description,price,stock FROM products WHERE id=?", (pid,)).fetchone()
      d = form("Редактировать", tuple(p))
      if d:
        with db() as c:
          c.execute("UPDATE products SET name=?,description=?,price=?,stock=? WHERE id=?", (*d, pid))
          c.commit()
        self.show_products_admin()

    def delete() -> None:
      if tree.selection() and messagebox.askyesno("Удалить", "Удалить товар?"):
        pid = tree.item(tree.selection()[0])["values"][0]
        with db() as c:
          c.execute("DELETE FROM products WHERE id=?", (pid,))
          c.commit()
        self.show_products_admin()

    bf = ttk.Frame(self)
    bf.pack(pady=8)
    for t, cmd in [("Добавить", add), ("Изменить", edit), ("Удалить", delete), ("Назад", self.show_menu)]:
      ttk.Button(bf, text=t, command=cmd).pack(side="left", padx=4)

  def show_orders_admin(self) -> None:
    self.clear()
    ttk.Label(self, text="Управление заказами", font=("", 14, "bold")).pack(pady=8)
    tree = ttk.Treeview(self, columns=("id", "user", "date", "status"), show="headings")
    for c, t in zip(tree["columns"], ("№", "Клиент", "Дата", "Статус")):
      tree.heading(c, text=t)
    tree.pack(fill="both", expand=True, padx=8, pady=8)
    with db() as c:
      for r in c.execute(
        "SELECT o.id,u.fio,o.created_at,o.status FROM orders o JOIN users u ON u.id=o.user_id ORDER BY o.id DESC"
      ):
        tree.insert("", "end", values=(r["id"], r["fio"], r["created_at"], r["status"]))

    def edit() -> None:
      if not tree.selection():
        return
      oid = tree.item(tree.selection()[0])["values"][0]
      st = simpledialog.askstring("Статус", "Новый статус:", parent=self)
      if st:
        with db() as c:
          c.execute("UPDATE orders SET status=? WHERE id=?", (st, oid))
          c.commit()
        self.show_orders_admin()

    def delete() -> None:
      if tree.selection() and messagebox.askyesno("Удалить", "Удалить заказ?"):
        oid = tree.item(tree.selection()[0])["values"][0]
        with db() as c:
          c.execute("DELETE FROM order_items WHERE order_id=?", (oid,))
          c.execute("DELETE FROM orders WHERE id=?", (oid,))
          c.commit()
        self.show_orders_admin()

    bf = ttk.Frame(self)
    bf.pack(pady=8)
    for t, cmd in [("Изменить статус", edit), ("Удалить", delete), ("Назад", self.show_menu)]:
      ttk.Button(bf, text=t, command=cmd).pack(side="left", padx=4)

  def show_users_admin(self) -> None:
    self.clear()
    ttk.Label(self, text="Пользователи", font=("", 14, "bold")).pack(pady=8)
    tree = ttk.Treeview(self, columns=("id", "login", "fio", "role"), show="headings")
    for c, t in zip(tree["columns"], ("ID", "Логин", "ФИО", "Роль")):
      tree.heading(c, text=t)
    tree.pack(fill="both", expand=True, padx=8, pady=8)
    with db() as c:
      for u in c.execute(
        "SELECT u.id,u.login,u.fio,r.name role FROM users u JOIN roles r ON r.id=u.role_id"
      ):
        tree.insert("", "end", values=(u["id"], u["login"], u["fio"], u["role"]))

    def form(title: str, vals: tuple | None = None) -> tuple | None:
      w = tk.Toplevel(self)
      w.title(title)
      w.grab_set()
      labels = ["Логин", "Пароль", "ФИО", "Роль (user/manager/admin)"]
      es = []
      for i, lbl in enumerate(labels):
        ttk.Label(w, text=lbl).grid(row=i, column=0, padx=6, pady=4)
        e = ttk.Entry(w, width=30, show="*" if i == 1 else "")
        e.grid(row=i, column=1, padx=6, pady=4)
        if vals and i != 1:
          e.insert(0, str(vals[i]))
        es.append(e)
      out: list = []

      def ok() -> None:
        if not es[0].get().strip() or not es[2].get().strip():
          messagebox.showerror("Ошибка", "Заполните логин и ФИО", parent=w)
          return
        out.extend([es[0].get().strip(), es[1].get(), es[2].get().strip(), es[3].get().strip()])
        w.destroy()

      ttk.Button(w, text="Сохранить", command=ok).grid(row=4, column=0, columnspan=2, pady=8)
      w.wait_window()
      return tuple(out) if len(out) == 4 else None

    def add() -> None:
      d = form("Добавить пользователя")
      if not d:
        return
      login, pwd, fio, role = d
      with db() as c:
        rid = c.execute("SELECT id FROM roles WHERE name=?", (role,)).fetchone()
        if not rid:
          messagebox.showerror("Ошибка", "Неверная роль")
          return
        c.execute(
          "INSERT INTO users(login,password_hash,fio,role_id) VALUES(?,?,?,?)",
          (login, hp(pwd or "123"), fio, rid["id"]),
        )
        c.commit()
      self.show_users_admin()

    def edit() -> None:
      if not tree.selection():
        return
      uid = tree.item(tree.selection()[0])["values"][0]
      with db() as c:
        u = c.execute(
          "SELECT u.login,u.fio,r.name FROM users u JOIN roles r ON r.id=u.role_id WHERE u.id=?", (uid,)
        ).fetchone()
      d = form("Изменить", (u["login"], "", u["fio"], u["name"]))
      if not d:
        return
      login, pwd, fio, role = d
      with db() as c:
        rid = c.execute("SELECT id FROM roles WHERE name=?", (role,)).fetchone()
        if not rid:
          messagebox.showerror("Ошибка", "Неверная роль")
          return
        if pwd:
          c.execute(
            "UPDATE users SET login=?,password_hash=?,fio=?,role_id=? WHERE id=?",
            (login, hp(pwd), fio, rid["id"], uid),
          )
        else:
          c.execute("UPDATE users SET login=?,fio=?,role_id=? WHERE id=?", (login, fio, rid["id"], uid))
        c.commit()
      self.show_users_admin()

    def delete() -> None:
      if tree.selection() and messagebox.askyesno("Удалить", "Удалить пользователя?"):
        uid = tree.item(tree.selection()[0])["values"][0]
        with db() as c:
          c.execute("DELETE FROM users WHERE id=?", (uid,))
          c.commit()
        self.show_users_admin()

    bf = ttk.Frame(self)
    bf.pack(pady=8)
    for t, cmd in [("Добавить", add), ("Изменить", edit), ("Удалить", delete), ("Назад", self.show_menu)]:
      ttk.Button(bf, text=t, command=cmd).pack(side="left", padx=4)


if __name__ == "__main__":
  init_db()
  App().mainloop()
