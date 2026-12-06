"""Controls placed over the native VLC surface, all actions use App.command."""
import time
import tkinter as tk
import tkinter.font as tkfont


class Hover:
    def __init__(self):
        self.point = None
        self.until = 0

    def visible(self, point, inside, on_bar, now):
        if not inside:
            self.point = None
            return False
        if point != self.point:
            self.point = point
            self.until = now + 2.5
        return on_bar or now < self.until


def tones(hex_color):
    channels = [int(hex_color[i:i + 2], 16) for i in (1, 3, 5)]
    def mix(base, weight):
        return '#' + ''.join(f'{round(base * (1 - weight) + n * weight):02x}' for n in channels)
    # Near-neutral bar with a hint of the theme; light tint of the theme for text accents.
    return mix(16, .05), mix(36, .14), mix(255, .58)


# Windows 11 ships Segoe Fluent Icons, Windows 10 Segoe MDL2 Assets; both share these code points.
GLYPHS = {'play': '\ue768', 'pause': '\ue769', 'volume': '\ue767', 'mute': '\ue74f', 'close': '\ue8bb'}
FALLBACK = {'play': '▶', 'pause': '❚❚', 'volume': '♪', 'mute': '♪̸', 'close': '×'}


def icon_font(root):
    try:
        families = set(tkfont.families(root))
    except tk.TclError:
        return None
    return next((f for f in ('Segoe Fluent Icons', 'Segoe MDL2 Assets') if f in families), None)


def clock(seconds):
    seconds = max(0, int(seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f'{h}:{m:02}:{s:02}' if h else f'{m}:{s:02}'


class VlcControls:
    def __init__(self, win, state, command, theme, destinations=lambda: [], everyone=lambda action: None):
        self.win, self.state, self.command, self.theme = win, state, command, theme
        self.destinations, self.everyone = destinations, everyone
        self.icons = icon_font(win)
        self.flash_until = 0
        self.hover = Hover()
        self.editing = False
        self.syncing = False
        self.volume_until = 0
        self.last_theme = None
        self.last_quality = None
        self.bg, self.face, self.ink = tones(theme())
        self.bar = tk.Frame(win, bg=self.bg, padx=10, pady=7, highlightthickness=1, highlightbackground=self.face)
        self.seek = tk.Scale(self.bar, orient='horizontal', from_=0, to=1, showvalue=False,
                             sliderlength=13, width=5, bd=0, highlightthickness=0, relief='flat', bg=self.bg,
                             troughcolor=self.face, activebackground=self.ink)
        self.seek.pack(fill='x')
        self.seek.bind('<ButtonPress-1>', lambda e: setattr(self, 'editing', True))
        self.seek.bind('<ButtonRelease-1>', self.commit_seek)
        self.row = tk.Frame(self.bar, bg=self.bg)
        self.row.pack(fill='x', pady=(4, 0))
        self.play = self.button(self.row, self.glyph('pause'), self.toggle, icon=True)
        self.back = self.button(self.row, '−10', lambda: self.act('jump', -10))
        self.forward = self.button(self.row, '+10', lambda: self.act('jump', 10))
        self.live = tk.Label(self.row, text='● AO VIVO', fg='#ff6473', bg=self.bg, font=('Segoe UI', 9))
        self.time = tk.Label(self.row, text='0:00', fg=self.ink, bg=self.bg, font=('Segoe UI', 9))
        self.time.pack(side='left', padx=7)
        self.volume = self.button(self.row, self.glyph('volume'), self.show_volume, side='right', icon=True)
        self.quality = tk.Menubutton(self.row, text='Original ⌄', bg=self.bg, fg='white', relief='flat', padx=9)
        self.quality.pack(side='right', padx=2)
        self.quality_menu = tk.Menu(self.quality, tearoff=False)
        self.quality.configure(menu=self.quality_menu)
        self.rate = tk.Menubutton(self.row, text='1× ⌄', bg=self.bg, fg='white', relief='flat', padx=9)
        self.rate.pack(side='right', padx=2)
        rate_menu = tk.Menu(self.rate, tearoff=False)
        for value in (.5, .75, 1, 1.25, 1.5, 2, 4, 8, 16):
            rate_menu.add_command(label=f'{value:g}×', command=lambda v=value: self.act('rate', v))
        self.rate.configure(menu=rate_menu)
        self.close = self.button(win, self.glyph('close'), lambda: self.act('close'), pack=False, icon=True)
        self.close.configure(padx=10, pady=6)
        self.brand = tk.Label(win, text='TelaDrop', bg=self.bg, fg=self.ink, font=('Segoe UI Semibold', 10), padx=8, pady=3)
        self.popup = tk.Frame(win, bg=self.bg, padx=8, pady=8, highlightthickness=1, highlightbackground=self.face)
        self.percent = tk.Label(self.popup, text='20%', fg='white', bg=self.bg)
        self.percent.pack()
        self.slider = tk.Scale(self.popup, from_=100, to=0, orient='vertical', length=130,
                               showvalue=False, width=5, sliderlength=14, bg=self.bg, troughcolor=self.face,
                               highlightthickness=0, bd=0, command=self.set_volume)
        self.slider.pack()
        self.feedback = tk.Label(win, bg=self.face, fg='white', font=('Segoe UI Semibold', 20), padx=24, pady=18)
        self.flash = tk.Label(win, bg=self.face, fg='white', font=(self.icons or 'Segoe UI', 30), padx=26, pady=22)
        self.menu = tk.Menu(win, tearoff=False)
        self.error = tk.Label(win, bg=self.bg, fg='#ffd4dd', wraplength=350)
        self.win.bind('<Button-1>',self.surface_click,add='+')
        self.win.bind('<Button-3>',self.open_menu,add='+')
        self.win.bind('<MouseWheel>',lambda e:self.act('volume_delta',5 if e.delta>0 else -5),add='+')
        for key,action in (('<space>',self.toggle),('<Left>',lambda:self.jump(-10)),('<Right>',lambda:self.jump(10)),
                           ('<Up>',lambda:self.act('volume_delta',5)),('<Down>',lambda:self.act('volume_delta',-5)),('<m>',self.toggle_audio)):
            self.win.bind(key,lambda e,a=action:a(),add='+')
        self.win.after(120, self.update)

    def glyph(self, name):
        return GLYPHS[name] if self.icons else FALLBACK[name]

    def surface_click(self,event):
        if event.widget is not self.win and getattr(event.widget,'master',None) is not self.win:return
        if event.widget in (self.bar,self.close,self.brand,self.popup,self.feedback,self.error,self.flash):return
        try:self.win.focus_force()
        except tk.TclError:pass
        fraction=(event.x_root-self.win.winfo_rootx())/max(1,self.win.winfo_width())
        if fraction<.33 or fraction>.67:self.jump(-10 if fraction<.33 else 10)
        else:
            playing=self.state().get('playing')
            self.toggle();self.show_flash('pause' if playing else 'play')

    def jump(self, seconds):
        if self.state().get('seekable'):self.act('jump',seconds)
        else:
            self.feedback.configure(text='Ao vivo\nnão dá para avançar')
            self.feedback.place(relx=.5, rely=.45, anchor='center');self.feedback.lift()
            self.win.after(1400,self.feedback.place_forget)

    def show_flash(self, name):
        self.flash.configure(text=self.glyph(name))
        self.flash.place(relx=.5, rely=.45, anchor='center');self.flash.lift()
        self.flash_until = time.monotonic() + .6

    def toggle_audio(self):
        data=self.state()
        self.act('volume',0 if data.get('volume') else 20)

    def open_menu(self, event):
        data=self.state();menu=self.menu;menu.delete(0,'end')
        menu.add_command(label='Pausar' if data.get('playing') else 'Continuar',command=self.toggle)
        menu.add_command(label='Ouvir este vídeo',command=lambda:self.act('select'))
        menu.add_command(label='Silenciar' if data.get('volume') else 'Ativar som',command=self.toggle_audio)
        targets=tk.Menu(menu,tearoff=False)
        for label,(monitor,area),busy in self.destinations():
            targets.add_command(label=label+(' (ocupada)' if busy else ''),state='disabled' if busy else 'normal',
                                command=lambda m=monitor,a=area:self.command('move',{'monitor':m,'area':a}))
        menu.add_cascade(label='Mover para',menu=targets)
        menu.add_command(label='Fechar este vídeo',command=lambda:self.act('close'))
        menu.add_separator()
        menu.add_command(label='Pausar todos',command=lambda:self.everyone('pause'))
        menu.add_command(label='Continuar todos',command=lambda:self.everyone('play'))
        menu.add_command(label='Fechar todos',command=lambda:self.everyone('close_all'))
        menu.add_command(label='Abrir painel do TelaDrop',command=lambda:self.everyone('show_menu'))
        try:menu.tk_popup(event.x_root,event.y_root)
        finally:menu.grab_release()

    def button(self, parent, text, callback, side='left', pack=True, icon=False):
        font = (self.icons, 13) if icon and self.icons else ('Segoe UI Semibold', 10)
        button = tk.Button(parent, text=text, command=callback, bg=self.bg, fg='white',
                           activebackground=self.face, activeforeground='white', relief='flat',
                           bd=0, padx=9, pady=4, font=font, cursor='hand2', takefocus=True)
        if pack:
            button.pack(side=side, padx=2)
        return button

    def act(self, action, value=None):
        try:
            # Selecting a player's volume also selects its audio output.
            if action == 'volume':
                self.command('select')
            self.command(action, value)
            if self.error.winfo_exists():
                self.error.place_forget()
        except Exception as error:
            if self.error.winfo_exists():
                self.error.configure(text=str(error))
                self.error.place(relx=.5, rely=.5, anchor='center')
                self.win.after(2500, self.error.place_forget)

    def toggle(self):
        self.act('pause' if self.state()['playing'] else 'play')

    def commit_seek(self, event=None):
        value = self.seek.get()
        self.editing = False
        self.act('seek', value)

    def show_volume(self):
        self.volume_until = time.monotonic() + 2
        self.popup.place(relx=1, rely=1, x=-18, y=-95, anchor='se')
        self.popup.lift()

    def set_volume(self, value):
        if self.syncing:
            return
        self.volume_until = time.monotonic() + 2
        self.percent.configure(text=f'{int(float(value))}%')
        self.act('volume', int(float(value)))

    def inside(self, widget, x, y):
        return widget.winfo_ismapped() and (0 <= x-widget.winfo_rootx() < widget.winfo_width()
                   and 0 <= y-widget.winfo_rooty() < widget.winfo_height())

    def update(self):
        if not self.win.winfo_exists():
            return
        try:
            data = self.state()
            color = self.theme()
            if color != self.last_theme:
                self.last_theme = color
                self.bg, self.face, self.ink = tones(color)
                for widget in (self.bar, self.row, self.popup, self.brand, self.live, self.time, self.percent,
                               self.play, self.back, self.forward, self.volume, self.quality, self.rate, self.close):
                    widget.configure(bg=self.bg)
                self.seek.configure(bg=self.bg, troughcolor=self.face, activebackground=color)
                self.slider.configure(bg=self.bg, troughcolor=self.face, activebackground=color)
                self.brand.configure(fg=self.ink)
                self.feedback.configure(bg=self.face)
            x, y = self.win.winfo_pointerxy()
            now = time.monotonic()
            visible = self.hover.visible((x, y), self.inside(self.win, x, y),
                                        self.inside(self.bar, x, y) or self.inside(self.popup, x, y), now)
            if visible:
                if not self.bar.winfo_ismapped():
                    self.bar.place(relx=.5, rely=1, y=-12, anchor='s', relwidth=.96)
                    self.close.place(relx=1, x=-12, y=10, anchor='ne')
                    self.brand.place(x=14, y=14)
                    for widget in (self.bar, self.close, self.brand):widget.lift()
                self.play.configure(text=self.glyph('pause' if data['playing'] else 'play'))
                for widget in (self.seek, self.back, self.forward, self.rate):
                    widget.configure(state='normal' if data['seekable'] else 'disabled')
                self.seek.configure(to=max(1, data['duration']))
                if not self.editing:self.seek.set(data['time'])
                self.time.configure(text=clock(data['time'])+' / '+clock(data['duration']) if data['duration'] else 'Carregando…')
                if data['is_live']:
                    self.time.pack_forget()
                    self.live.pack(side='left', padx=6)
                else:
                    self.live.pack_forget()
                    if not self.time.winfo_ismapped():self.time.pack(side='left', padx=7)
                # Preserve the two right-hand controls even in small cells.
                compact = self.win.winfo_width() < 480
                for widget in (self.back, self.forward):
                    if compact:widget.pack_forget()
                    elif not widget.winfo_manager():widget.pack(side='left', after=self.play, padx=2)
                if compact:self.time.pack_forget()
                self.rate.configure(text=f'{data["rate"]:g}× ⌄')
                choices = data.get('qualities', [])
                signature = repr(choices)
                if signature != self.last_quality:
                    self.last_quality = signature
                    self.quality_menu.delete(0, 'end')
                    for choice in choices:
                        self.quality_menu.add_command(label=choice['label'], command=lambda v=choice['id']:self.act('quality', v))
                self.quality.configure(text=next((q['label'] for q in choices if q['id']==data.get('quality')), 'Original')+' ⌄',
                                       state='normal' if choices else 'disabled')
            else:
                for widget in (self.bar, self.close, self.brand, self.popup):widget.place_forget()
            if self.inside(self.popup, x, y):self.volume_until = now + 2
            if now > self.volume_until:self.popup.place_forget()
            if self.popup.winfo_ismapped():
                self.syncing = True
                self.slider.set(data['volume'])
                self.syncing = False
                self.percent.configure(text=f'{data["volume"]}%')
            self.volume.configure(text=self.glyph('volume' if data['audio_active'] and data.get('volume') else 'mute'))
            if now > self.flash_until:self.flash.place_forget()
            jump = data['jump_total']
            if jump:
                self.feedback.configure(text=('≪' if jump < 0 else '≫')+f'\n{jump:+g} s')
                self.feedback.place(relx=.23 if jump < 0 else .77, rely=.45, anchor='center')
                self.feedback.lift()
            else:self.feedback.place_forget()
        except (tk.TclError, KeyError):
            return
        self.win.after(120, self.update)


def vlc_bar(win, state, command, theme=lambda:'#FF5C4D', destinations=lambda: [], everyone=lambda action: None):
    return VlcControls(win, state, command, theme, destinations, everyone)
