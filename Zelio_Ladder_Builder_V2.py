import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from pathlib import Path
import json, re, os
from zm2builder import ZM2Builder
BASE=Path(__file__).resolve().parent

def address(s):
    m=re.fullmatch(r'([IQMTC])([1-9][0-9]*)',s.strip().upper())
    if not m: raise ValueError('Adresse invalide : '+s)
    return m[1],int(m[2])

def parse(contacts, coil, branch):
    cs=[]
    for i,s in enumerate(contacts.split(),1):
        neg=s.startswith('/')
        k,n=address(s.lstrip('/'))
        cs.append((i,k,n,neg))
    if not 1<=len(cs)<=5: raise ValueError('Utiliser 1 à 5 contacts par ligne.')
    if branch.strip():
        b=int(branch)
        if b<1 or coil.strip(): raise ValueError('Une branche doit référencer une ligne et ne pas avoir de bobine.')
        return cs,None,(b,1)
    a,mode=coil.split(); k,n=address(a)
    allowed={'Q':('direct','set','reset'),'M':('direct','set','reset'),'T':('command',),'C':('inc','reset')}
    if mode not in allowed.get(k,()): raise ValueError('Mode de bobine incompatible.')
    return cs,(k,n,mode),None

class App:
    def __init__(self,root):
        self.root=root; root.title('Zelio Ladder Builder V2 — Simulation uniquement'); root.geometry('1000x700')
        self.rows=[]; self.comments={}; self.timers={}; self.counters={}; self.last=None
        top=ttk.Frame(root,padding=10); top.pack(fill='x')
        ttk.Label(top,text='Zelio Ladder Builder V2',font=('Segoe UI',20)).pack(anchor='w')
        self.model=tk.StringVar(value='SR2B121BD_motor.zm2')
        ttk.Combobox(top,textvariable=self.model,values=['SR2B121BD_motor.zm2','SR2B201BD.zm2'],state='readonly',width=28).pack(anchor='w')
        bar=ttk.Frame(root,padding=8); bar.pack(fill='x')
        for label,fn in [('Nouveau',self.new),('Ouvrir projet',self.load),('Sauvegarder projet',self.save),('Commentaires',self.comment),('Temporisations',lambda:self.preset(self.timers,'T')),('Compteurs',lambda:self.preset(self.counters,'C')),('Générer .zm2',self.generate),('Ouvrir .zm2',self.open_zm2)]: ttk.Button(bar,text=label,command=fn).pack(side='left',padx=2)
        form=ttk.Frame(root,padding=8); form.pack(fill='x')
        self.fields=[tk.StringVar(value=x) for x in ('I1','Q1 direct','')]
        for label,v,w in zip(('Contacts (ex. I1 /I2 M1)','Bobine (ex. Q1 direct)','Branche de ligne (option)'),self.fields,(30,20,10)):
            f=ttk.Frame(form); f.pack(side='left',padx=4); ttk.Label(f,text=label).pack(anchor='w'); ttk.Entry(f,textvariable=v,width=w).pack()
        for label,fn in [('Ajouter',self.add),('Modifier',self.edit),('Supprimer',self.delete)]: ttk.Button(form,text=label,command=fn).pack(side='left',padx=2)
        ttk.Label(root,text='Modes : direct, set, reset, command (T), inc (C). / = NC. Branche : parallèle au premier contact seulement.').pack(anchor='w',padx=12)
        self.tree=ttk.Treeview(root,columns=('n','contacts','coil','branch'),show='headings',height=8,selectmode='browse'); self.tree.pack(fill='x',padx=10)
        for k,label,w in [('n','Ligne',60),('contacts','Contacts en série',350),('coil','Bobine',180),('branch','Branche de',100)]: self.tree.heading(k,text=label); self.tree.column(k,width=w)
        self.tree.bind('<<TreeviewSelect>>',self.select)
        frame=ttk.Frame(root); frame.pack(fill='both',expand=True,padx=10,pady=8)
        self.canvas=tk.Canvas(frame,bg='white'); scroll=ttk.Scrollbar(frame,command=self.canvas.yview); self.canvas.configure(yscrollcommand=scroll.set); scroll.pack(side='right',fill='y'); self.canvas.pack(fill='both',expand=True)
        self.refresh()
    def error(self,e): messagebox.showerror('Erreur',str(e))
    def current(self):
        r=[v.get().strip() for v in self.fields]; parse(*r); return r
    def index(self):
        s=self.tree.selection(); return int(s[0]) if s else None
    def select(self,event=None):
        i=self.index()
        if i is not None:
            for v,s in zip(self.fields,self.rows[i]): v.set(s)
    def add(self):
        try:
            r=self.current()
            if r[2] and int(r[2])!=len(self.rows): raise ValueError('La branche doit suivre immédiatement sa ligne principale.')
            self.rows.append(r); self.refresh()
        except Exception as e:self.error(e)
    def edit(self):
        i=self.index()
        if i is None:return
        try:
            r=self.current()
            if r[2] and int(r[2])!=i: raise ValueError('La branche doit suivre immédiatement sa ligne principale.')
            self.rows[i]=r; self.refresh()
        except Exception as e:self.error(e)
    def delete(self):
        i=self.index()
        if i is None:return
        if any(r[2] for r in self.rows): return self.error('Supprimer d’abord les branches (sélectionner une branche).') if not self.rows[i][2] else self.remove(i)
        self.remove(i)
    def remove(self,i):
        self.rows.pop(i)
        for r in self.rows:
            if r[2] and int(r[2])>i+1:r[2]=str(int(r[2])-1)
        self.refresh()
    def refresh(self):
        self.tree.delete(*self.tree.get_children()); c=self.canvas;c.delete('all')
        for i,r in enumerate(self.rows):
            self.tree.insert('', 'end',iid=str(i),values=(i+1,*r)); y=45+i*65
            c.create_text(15,y,text=str(i+1)); c.create_line(35,y,850,y,fill='#304050')
            for j,s in enumerate(r[0].split()):
                x=110+j*125;c.create_rectangle(x-13,y-14,x+13,y+14,fill='white',outline='');c.create_line(x-10,y-13,x-10,y+13);c.create_line(x+10,y-13,x+10,y+13)
                if s.startswith('/'):c.create_line(x-15,y+15,x+15,y-15)
                c.create_text(x,y-24,text=s)
            if r[2]:
                c.create_text(760,y-20,text='Branche de '+r[2]);c.create_line(35,y-65,35,y);c.create_line(180,y-65,180,y)
                c.create_rectangle(181,y-3,855,y+3,fill='white',outline='')
            else:
                c.create_rectangle(785,y-16,825,y+16,fill='white',outline='');c.create_text(805,y,text='( )',font=('Segoe UI',16));c.create_text(805,y-24,text=r[1])
        c.configure(scrollregion=(0,0,880,max(200,len(self.rows)*65+35)))
    def new(self):
        if messagebox.askyesno('Nouveau','Effacer le projet affiché ?'):
            self.rows=[];self.comments={};self.timers={};self.counters={};self.refresh()
    def save(self):
        p=filedialog.asksaveasfilename(defaultextension='.json',filetypes=[('Projet JSON','*.json')]);
        if p: Path(p).write_text(json.dumps(dict(model=self.model.get(),rows=self.rows,comments=self.comments,timers=self.timers,counters=self.counters),ensure_ascii=False,indent=2),encoding='utf-8')
    def load(self):
        p=filedialog.askopenfilename(filetypes=[('Projet JSON','*.json')]);
        if not p:return
        try:
            d=json.loads(Path(p).read_text(encoding='utf-8')); [parse(*r) for r in d['rows']];self.model.set(d['model']);self.rows=d['rows'];self.comments=d.get('comments',{});self.timers=d.get('timers',{});self.counters=d.get('counters',{});self.refresh()
        except Exception as e:self.error(e)
    def comment(self):
        a=simpledialog.askstring('Commentaire','Adresse (I1, Q1...)');
        if not a:return
        try:address(a)
        except Exception as e:return self.error(e)
        a=a.upper();v=simpledialog.askstring('Commentaire',a,initialvalue=self.comments.get(a,''));
        if v is not None:self.comments[a]=v
    def preset(self,d,k):
        n=simpledialog.askinteger('Consigne',f'Numéro {k}',minvalue=1,maxvalue=28)
        if n is None:return
        v=simpledialog.askinteger('Consigne','Secondes entières' if k=='T' else 'Nombre de pièces',minvalue=1)
        if v is not None:d[str(n)]=v
    def generate(self):
        try:
            if not self.rows:raise ValueError('Ajouter une ligne.')
            b=ZM2Builder(BASE/'templates'/self.model.get());b.clear_io_comments();b.set_io_comments(self.comments)
            for i,r in enumerate(self.rows):
                cs,coil,branch=parse(*r)
                if branch and (branch[0]!=i or i==0 or self.rows[i-1][2] or len(cs)!=1):raise ValueError('Branche limitée à un contact sous une ligne principale.')
                b.add_row(contacts=cs,coil=coil,branch_of=branch)
            for n,v in self.timers.items():b.set_timer_preset(int(n),v)
            for n,v in self.counters.items():b.set_counter_preset(int(n),v)
            warnings=b.check_coil_conflicts()
            if warnings and not messagebox.askyesno('Avertissements','\n'.join(map(str,warnings))+'\nContinuer pour simulation ?'):return
            p=filedialog.asksaveasfilename(defaultextension='.zm2',filetypes=[('Zelio','*.zm2')]);
            if p:self.last=str(b.save(Path(p)));messagebox.showinfo('Fichier créé',self.last+'\nSimulation uniquement.')
        except Exception as e:self.error(e)
    def open_zm2(self):
        if not self.last:return self.error('Générer un fichier d’abord.')
        try:os.startfile(self.last)
        except OSError:self.error('Association Windows absente : ouvrir depuis Zelio Soft 2.\n'+self.last)

if __name__=='__main__':
    root=tk.Tk();App(root);root.mainloop()
