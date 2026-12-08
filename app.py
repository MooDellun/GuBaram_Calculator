"""봉황 공방 데스크톱 • Python 3.9+"""
import json
import os
import tkinter as tk
from tkinter import ttk
from pathlib import Path
from calculator import ROOT, RECIPES, enhance, craft

CONFIG = Path(os.getenv("LOCALAPPDATA") or Path.home()) / "BonghwangHelper" / "prices.json"
ACCENT = "#264d45"


def fmt(number):
    return f"{number:,.2f}".rstrip("0").rstrip(".")


class ScrollPane(ttk.Frame):
    def __init__(self, parent):
        super().__init__(parent)
        self.canvas = tk.Canvas(self, highlightthickness=0, background="#f7f6f1")
        bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        self.canvas.pack(side="left", fill="both", expand=True)
        self.body = ttk.Frame(self.canvas, padding=10)
        window = self.canvas.create_window(0, 0, anchor="nw", window=self.body)
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(window, width=e.width))
        self.body.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))


class Workshop:
    def __init__(self, root):
        self.root = root
        root.title("봉황 공방")
        root.geometry("392x580")
        root.minsize(355, 365)
        try:
            self.state = json.loads(CONFIG.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.state = {}
        self.prices = self.state.setdefault("prices", {})
        self.edits = self.state.setdefault("recipes", {})
        self.settings = self.state.setdefault("enhance", {})
        self.icons = {}
        self.save_job = None
        self.busy = False
        self.names = {}
        for i, recipe in enumerate(RECIPES):
            self.names.setdefault(recipe["name"], []).append(i)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(".", font=("Malgun Gothic", 9), background="#f7f6f1")
        style.configure("Value.TLabel", foreground=ACCENT, font=("Malgun Gothic", 11, "bold"))
        style.configure("Title.TLabel", foreground=ACCENT, font=("Malgun Gothic", 15, "bold"))
        header = ttk.Frame(root, padding=(12, 6))
        header.pack(fill="x")
        ttk.Label(header, text="봉황 공방", style="Title.TLabel").pack(side="left")
        self.pin = tk.BooleanVar(value=self.state.get("pin", True))
        ttk.Checkbutton(header, text="항상 위", variable=self.pin, command=self.toggle_pin).pack(side="right")
        root.attributes("-topmost", self.pin.get())
        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill="both", expand=True, padx=5, pady=(0, 5))
        self.ep, self.cp = ScrollPane(self.tabs), ScrollPane(self.tabs)
        self.tabs.add(self.ep, text="  강화 비용  ")
        self.tabs.add(self.cp, text="  조합 손익  ")
        self.build_enhance()
        self.build_craft()
        root.bind_all("<MouseWheel>", self.wheel, add="+")
        root.protocol("WM_DELETE_WINDOW", self.close)

    def wheel(self, event):
        if isinstance(event.widget, (tk.Listbox, ttk.Combobox)):
            return
        pane = (self.ep, self.cp)[self.tabs.index("current")]
        if pane.canvas.yview() != (0.0, 1.0):
            pane.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")

    def toggle_pin(self):
        self.root.attributes("-topmost", self.pin.get())
        self.state["pin"] = self.pin.get()
        self.queue_save()

    def queue_save(self):
        if self.save_job:
            self.root.after_cancel(self.save_job)
        self.save_job = self.root.after(400, self.save)

    def save(self):
        self.save_job = None
        CONFIG.parent.mkdir(parents=True, exist_ok=True)
        tmp = CONFIG.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(self.state, ensure_ascii=False), encoding="utf-8")
        tmp.replace(CONFIG)

    def close(self):
        try:
            self.save()
        finally:
            self.root.destroy()

    def photo(self, item):
        path = Path(item["icon"]).name
        if path not in self.icons:
            self.icons[path] = tk.PhotoImage(file=str(ROOT / "icons" / path))
        return self.icons[path]

    def entry(self, parent, row, label, variable, choices=None):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=2)
        if choices is None:
            widget = ttk.Entry(parent, textvariable=variable, width=15, justify="right")
        else:
            widget = ttk.Combobox(parent, textvariable=variable, values=choices, width=13, state="readonly")
        widget.grid(row=row, column=1, sticky="ew", padx=(7, 0), pady=2)
        return widget

    def build_enhance(self):
        frame = self.ep.body
        frame.columnconfigure(1, weight=1)
        self.evars = {}
        fields = [("start","현재 단계", "+0", [f"+{n}" for n in range(9)]),
                  ("goal","목표 단계", "+4", [f"+{n}" for n in range(1,10)]),
                  ("protect","비서 사용 시작", "사용 안 함", ["사용 안 함"]+[f"+{n} 도전부터" for n in range(4,10)]),
                  ("token","강화패 단가 (전)", "", None), ("scroll","비서 단가 (전)", "0", None),
                  ("weapon","+0 무기 재구매가 (전)", "0", None)]
        for row,(key,label,default,choices) in enumerate(fields):
            var = self.evars[key] = tk.StringVar(value=self.settings.get(key,default))
            widget = self.entry(frame,row,label,var,choices)
            if key=="scroll":
                self.scroll_field = widget
            var.trace_add("write",self.update_enhance)
        self.est = ttk.Label(frame, style="Value.TLabel", justify="left", wraplength=310)
        self.est.grid(row=6,column=0,columnspan=2,sticky="w",pady=10)
        self.est_rows = ttk.Label(frame,justify="left")
        self.est_rows.grid(row=7,column=0,columnspan=2,sticky="w")
        ttk.Label(frame,text="파괴 시 +0부터 재강화합니다. +4 이상 강화패 수량은 도감 추정값입니다.",wraplength=300).grid(row=8,column=0,columnspan=2,sticky="w",pady=10)
        self.update_enhance()

    def update_enhance(self,*args):
        self.settings.update({k:v.get() for k,v in self.evars.items()})
        self.queue_save()
        data = dict(self.settings)
        data["protect"] = 10 if data["protect"]=="사용 안 함" else int(data["protect"][1])
        used = data["protect"] <= int(data["goal"])
        self.scroll_field.configure(state="normal" if used else "disabled")
        if not used:
            data["scroll"] = 0
        try:
            result = enhance(data)
        except ValueError as exc:
            self.est.configure(text="강화패 단가를 입력하세요." if not data["token"] else str(exc))
            self.est_rows.configure(text="")
            return
        tokens,scrolls,buys = result["counts"]
        self.est.configure(text=f"예상 비용   {fmt(result['cost'])}전")
        lines = [f"강화패 {fmt(tokens)}개   ·   비서 {fmt(scrolls)}장",
                 f"재구매 {fmt(buys)}회   ·   한 번 이상 파괴 {fmt(result['risk']*100)}%", "", "단계별 예상 비용"]
        lines.extend(f"+{r[0]} → +{r[0]+1}     {fmt(r[-1])}전" for r in result["rows"])
        self.est_rows.configure(text="\n".join(lines))

    def build_craft(self):
        body = self.cp.body
        top = ttk.Frame(body)
        top.pack(fill="x")
        ttk.Label(top,text="아이템 검색").pack(side="left")
        self.query=tk.StringVar()
        ttk.Entry(top,textvariable=self.query).pack(side="left",fill="x",expand=True,padx=(8,0))
        self.results=tk.Listbox(body,height=3,exportselection=False,activestyle="none")
        self.results.pack(fill="x",pady=3)
        self.results.bind("<<ListboxSelect>>",self.pick)
        self.detail=ttk.Frame(body)
        self.detail.pack(fill="x")
        self.query.trace_add("write",self.search)
        self.search()

    def search(self,*args):
        names=[n for n in self.names if self.query.get().strip() in n]
        self.results.delete(0,"end")
        for n in names:
            self.results.insert("end",n)
        if names:
            self.results.selection_set(0)
            self.pick()
        else:
            for w in self.detail.winfo_children():
                w.destroy()
            ttk.Label(self.detail,text="검색 결과가 없습니다.").pack(pady=10)

    def pick(self,*args):
        pos=self.results.curselection()
        if pos:
            self.show(self.names[self.results.get(pos[0])][0])

    def show(self,index):
        self.busy=True
        for w in self.detail.winfo_children():
            w.destroy()
        r=RECIPES[index]
        self.index=index
        self.edit=self.edits.setdefault(f"{r['id']}-{r['variant']}",{})
        title=ttk.Frame(self.detail)
        title.pack(fill="x",pady=(5,2))
        ttk.Label(title,image=self.photo(r),text="  "+r["name"],compound="left",style="Value.TLabel").pack(side="left")
        variants=self.names[r["name"]]
        if len(variants)>1:
            combo=ttk.Combobox(title,values=[f"조합식 {RECIPES[k]['variant']}" for k in variants],width=8,state="readonly")
            combo.current(variants.index(index))
            combo.pack(side="right")
            combo.bind("<<ComboboxSelected>>",lambda _: self.show(variants[combo.current()]))
        table=ttk.Frame(self.detail)
        table.pack(fill="x")
        table.columnconfigure(0,weight=1)
        for c,title in enumerate(("필요 재료","수량","개당 가격 (전)")):
            ttk.Label(table,text=title).grid(row=0,column=c,sticky="w")
        self.mvars={}
        for row,m in enumerate(r["materials"],1):
            name=m["name"]
            ttk.Label(table,image=self.photo(m),compound="left",text=" "+name+(" (이미지 미등록)" if m["icon"]=="unlisted.png" else "")).grid(row=row,column=0,sticky="w")
            ttk.Label(table,text=str(m["qty"])).grid(row=row,column=1,padx=4)
            var=self.mvars[name]=tk.StringVar(value=self.prices.get(name,""))
            ttk.Entry(table,textvariable=var,width=11,justify="right").grid(row=row,column=2)
            var.trace_add("write",self.update_craft)
        fields=ttk.Frame(self.detail)
        fields.pack(fill="x",pady=5)
        fields.columnconfigure(1,weight=1)
        self.cvars={}
        for row,(key,label,default) in enumerate([("fee","필요 금전 (전)",r["fee"]),("rate","성공 확률 (%)",r["rate"]),("sale","실수령 판매가 (전)",""),("refund","실패 회수액 (자동/직접)","")]):
            var=self.cvars[key]=tk.StringVar(value=self.edit.get(key,default) if default is not None else self.edit.get(key,""))
            self.entry(fields,row,label,var)
            var.trace_add("write",self.update_craft)
        self.reftext=ttk.Label(self.detail,wraplength=320)
        self.reftext.pack(anchor="w")
        self.profit=ttk.Label(self.detail,style="Value.TLabel",justify="left",wraplength=320)
        self.profit.pack(anchor="w",pady=(7,2))
        self.stats=ttk.Label(self.detail,justify="left")
        self.stats.pack(anchor="w")
        self.busy=False
        self.update_craft()

    def update_craft(self,*args):
        if self.busy:
            return
        r=RECIPES[self.index]
        self.prices.update({n:v.get() for n,v in self.mvars.items()})
        self.edit.update({k:v.get() for k,v in self.cvars.items()})
        self.queue_save()
        try:
            items=r["fail"] or []
            auto=sum(float(self.prices.get(m['name']) or 0)*m['qty'] for m in items)
            names=", ".join(f"{m['name']} ×{m['qty']}" for m in items) or "없음"
            self.reftext.configure(text=f"실패 반환: {names}  ·  회수액을 비우면 {fmt(auto)}전 적용")
            d=craft(dict(self.edit,index=self.index,prices=self.prices,refund=self.edit["refund"] or auto))
        except ValueError as exc:
            self.profit.configure(text=str(exc))
            self.stats.configure(text="")
            return
        self.profit.configure(text=f"1회 기대 순손익   {fmt(d['profit'])}전")
        roi="—" if d["roi"] is None else fmt(d["roi"]*100)+"%"
        ratio="—" if d["payoff"] is None else fmt(d["payoff"])+" : 1"
        self.stats.configure(text=f"시도 비용  {fmt(d['cost'])}전     수익률  {roi}\n손익분기 판매가  {fmt(d['breakeven'])}전     손익비  {ratio}")


if __name__=="__main__":
    root=tk.Tk()
    Workshop(root)
    root.mainloop()
