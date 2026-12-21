"""Minimal native file picker for private commercial studies."""
import datetime
import os
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from . import atelier, porcelain


def main():
    win = tk.Tk()
    win.title('JulyArtist   /   广告导演')
    win.minsize(560,390)
    box = ttk.Frame(win,padding=26)
    box.pack(fill='both',expand=True)
    ttk.Label(box,text='广告导演室',font=('Microsoft YaHei',20)).pack(anchor='w')
    ttk.Label(box,text='只处理有权使用的图片与片段。输出保存在本机 studio/atelier。').pack(anchor='w',pady=10)
    items = list(atelier.STYLES)
    choice = ttk.Combobox(box,values=[atelier.STYLES[s][0] for s in items],state='readonly')
    choice.current(1)
    choice.pack(fill='x',pady=6)
    status = tk.StringVar(value='前两项输出分镜和镜头指令。生成模型请按部署手册单独配置。')

    def process(mode):
        files = filedialog.askopenfilenames(title='选择主体图，按顺序绑定' if mode!='cup' else '选一张正面杯身印刷图，不含杯盖与背景',
            filetypes=[('图片','*.png *.jpg *.jpeg *.webp')])
        if not files:
            return
        out = Path('studio/atelier')/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        try:
            if mode=='cup':
                if len(files)!=1:
                    raise ValueError('仅选择一张正面印刷图')
                voice = filedialog.askopenfilename(title='可选 3.35 秒内尾句，取消则只用配乐',
                    filetypes=[('声音','*.wav *.mp3 *.flac')])
                out.mkdir(parents=True)
                result = out/'review.mp4'
                status.set('正在渲染五镜纸杯试片，窗口将在完成后恢复。')
                win.update_idletasks()
                porcelain.film(files[0],result,720,voice or None)
            else:
                subject = simpledialog.askstring('拍摄意图','写明每张图对应的角色、商品、想讲的事件和不可改细节。')
                if not subject:
                    return
                ref = filedialog.askopenfilename(title='换角必选原片，创作可取消',
                    filetypes=[('视频','*.mp4 *.mov')])
                if mode=='cast' and not ref:
                    return
                status.set('正在分析，完成后将打开本地导演工作本。')
                win.update_idletasks()
                atelier.direct(out,files,items[choice.current()],subject,Path(ref) if ref else None,
                               mode=='cast',os.getenv('JULY_ATELIER_VISION') or None)
                result = out/'index.html'
            status.set(str(result))
            webbrowser.open(result.resolve().as_uri())
        except Exception as exc:
            status.set('任务已暂停，请核对输入或部署条件。')
            messagebox.showerror('无法交付',str(exc))

    for label,mode in [('照片创作　/　生成导演工作本','create'),('参考片换角　/　生成逐镜排查表','cast'),
                       ('纸杯试拍　/　独立五镜，需 C 编译器','cup')]:
        ttk.Button(box,text=label,command=lambda m=mode:process(m)).pack(fill='x',pady=6,ipady=4)
    ttk.Label(box,textvariable=status,wraplength=490).pack(anchor='w',pady=9)
    win.mainloop()


if __name__=='__main__':
    main()
