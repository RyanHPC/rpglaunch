"""Run in a fresh Python process. Qt raster event batches, not compositor FPS."""
import os, sys, tempfile, statistics, time, json
from pathlib import Path
from unittest.mock import patch
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage
from PySide6.QtCore import QThreadPool
from rpgrimoire import library,config
from rpgrimoire.gui_qt import Window

def run(n, root):
    games=[]
    img=QImage(1600,2000,QImage.Format_RGB32)
    img.fill(0xff4466aa)
    img.save(str(root/'base.jpg'))
    for i in range(n):
        f=root/f'{i}.jpg'
        if not f.exists(): os.link(root/'base.jpg',f)
        games.append(library.Game(str(i),'',f'Game {i:03}','rmxp',cover=str(f)))
    def measure(fn):
        start=time.perf_counter()
        fn()
        app.processEvents()
        return round((time.perf_counter()-start)*1000,3)
    def show():
        nonlocal w
        w=Window(config.validate({}))
        w.show()
    def settle():
        for _ in range(4):
            app.processEvents()
            QThreadPool.globalInstance().waitForDone()
    w=None
    with patch.object(library,'load_index',return_value=games):
        first=measure(show)
        settle()
        bar=w.grid.verticalScrollBar()
        frames=[]
        for i in range(1,181):
            m=max(1,bar.maximum())
            frames.append(measure(lambda:bar.setValue(m-abs(i*65%(2*m)-m))))
        settle()
        resize=[measure(lambda:w.resize(1280-i*8,820)) for i in range(1,21)]
        settle()
        switch=[measure(w.views[i%2].click) for i in range(1,7)]
        settle()
        w.close()
        return dict(n=n,first=first,avg=statistics.mean(frames),worst=max(frames),resize=statistics.mean(resize),switch=statistics.mean(switch))

if __name__=='__main__':
    app=QApplication([]); app.setStyle('Fusion')
    with tempfile.TemporaryDirectory() as tmp:
        config.CACHE_DIR=Path(tmp)
        print(json.dumps([run(n,Path(tmp)) for n in (22,500)]))
