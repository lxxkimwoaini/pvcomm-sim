"""Regenerate proposal figures 4-1 and 5-1 to 5-7 only (Python 3.10+).

Run from anywhere: python scripts/generate_proposal_figures.py
Dependencies: matplotlib>=3.10, numpy, fonttools, Noto Serif/Sans CJK SC.
Plot coordinates are points at 5.4 inches. All curves illustrate mechanisms;
no simulation logs or fitted model results are used.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import warnings
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Polygon
from fontTools.ttLib import TTCollection
import numpy as np

OUT = Path(__file__).resolve().parents[1] / "docs/proposal/figures"
OUT.mkdir(parents=True, exist_ok=True)
B, T, O, R = "#2B5C8F", "#1B8A6B", "#D95F02", "#C93B2B"
PB, PT, PO = "#EAF2FA", "#E8F6F1", "#FDEEE8"
Y, G, A = "#FFF3D4", "#FCECC8", "#F6D776"
K, S, L, W = "#1A1A1A", "#5A6572", "#E5E7EB", "white"
D = "#89651E"
WIDTH = 388.8
TMP = TemporaryDirectory()
warnings.filterwarnings("error", message="Glyph .* missing.*")
mpl.rcParams.update({"mathtext.fontset":"stix", "font.family":"DejaVu Serif",
                     "axes.spines.right":False, "axes.spines.top":False,
                     "axes.linewidth":.65, "axes.edgecolor":S,"text.color":K,
                     "font.size":8.7, "lines.solid_capstyle":"round"})

def fonts():
    # Matplotlib often selects the Japanese face of a TTC by default.
    pool = sorted(set(fm.findSystemFonts()))
    result = {}
    for kind in ("Serif","Sans"):
        for bold in (False,True):
            weight = "Bold" if bold else "Regular"
            paths = [p for p in pool if f"Noto{kind}CJK-{weight}.ttc" in p]
            if paths:
                coll = TTCollection(paths[0], lazy=True)
                font = next(f for f in coll.fonts if f["name"].getDebugName(1)==f"Noto {kind} CJK SC")
                path = Path(TMP.name) / f"{kind}{weight}.otf"
                font.save(path)
                coll.close()
            else:
                path = fm.findfont(fm.FontProperties(family=f"Noto {kind} SC", weight=weight.lower()),fallback_to_default=False)
            result[kind,bold] = fm.FontProperties(fname=path)
    return result

FP = fonts()
FORM = r"$P_i^{\mathrm{tar}}(t)=\min\{P_i^{\mathrm{av}}(t),L_i^{\mathrm{eff}}(t)\}$"

def start(height,serif=False):
    global fig,ax,H,style,labels
    style = "Serif" if serif else "Sans"
    labels = []
    H = height
    fig = plt.figure(figsize=(WIDTH/72,H/72),dpi=300,facecolor=W)
    ax = fig.add_axes([0,0,1,1],xlim=(0,WIDTH),ylim=(H,0))
    ax.axis("off")

def txt(x,y,v,size=8.7,c=K,b=False,ha="center",**kw):
    assert size>=8.5
    font = FP[style,bool(b)] if not v.isascii() else fm.FontProperties(
        family="DejaVu Serif",weight="bold" if b else "normal")
    artist=ax.text(x,y,v,ha=ha,va="center",fontproperties=font,fontsize=size,
                   color=c,linespacing=1.13,zorder=9,**kw)
    labels.append(artist)

def panel(x,y,id_,title):
    txt(x,y,id_,11,K,True,"left")
    txt(x+13,y,title,9.4,K,True,"left")

def rect(x,y,w,h,fill=W,edge=L,rad=2,lw=.65):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle=f"round,pad=0,rounding_size={rad}",
                 fc=fill,ec=edge,lw=lw,zorder=0))

def line(x,y,X,Y,c=S,lw=.7,ls="-"):
    ax.plot([x,X],[y,Y],c=c,lw=lw,ls=ls,zorder=1)

def arrow(x,y,X,Y,c=S,lw=.9,ls="-",scale=6):
    ax.add_patch(FancyArrowPatch((x,y),(X,Y),arrowstyle="-|>",mutation_scale=scale,
                 color=c,linewidth=lw,linestyle=ls,shrinkA=0,shrinkB=0,zorder=2))

def dot(x,y,c=B,m="o",size=4,fill=W):
    ax.plot(x,y,m,mec=c,mew=.95,ms=size,mfc=fill,zorder=4)

def chart(x,y,w,h,xlim,ylim):
    p=fig.add_axes([x/WIDTH,1-(y+h)/H,w/WIDTH,h/H],xlim=xlim,ylim=ylim)
    p.tick_params(labelsize=8.6,colors=K,length=2.3,pad=2)
    p.set_axisbelow(True)
    p.grid(axis="y",color=L,ls="--",lw=.65)
    return p

def save(name):
    fig.canvas.draw()
    renderer=fig.canvas.get_renderer()
    boxes=[a.get_window_extent(renderer) for a in labels]
    for i,bb in enumerate(boxes):
        if not fig.bbox.contains(bb.x0,bb.y0) or not fig.bbox.contains(bb.x1,bb.y1):
            print(name,"edge",labels[i].get_text())
        for j in range(i):
            if bb.shrunk(.98,.8).overlaps(boxes[j].shrunk(.98,.8)):
                print(name,"check",labels[i].get_text(),labels[j].get_text())
    fig.savefig(OUT/f"fig{name}.png",dpi=300,facecolor=W)
    plt.close(fig)

def block(x,y):
    a=np.array([[-6,-4],[0,-4],[0,-8],[7,0],[0,8],[0,4],[-6,4]])
    ax.add_patch(Polygon(a+[x,y],closed=True,fc=A,ec=D,lw=.72))

def overview():
    start(275,True)
    rect(3,3,383,26,Y,K,5,.95)
    txt(194,16,"基于信息物理耦合建模的分布式光伏通信异常检测研究",12.5,K,1)
    for x,w,title in [(3,83,"关键问题"),(102,185,"研究内容"),(303,83,"研究目标")]:
        rect(x,34,w,19,G,D)
        txt(x+w/2,43,title,10.6,K,1)
    for i,y in enumerate((58,183)):
        for x in (94,295):
            block(x,y+44)
        for x,title,body in [
            (3,["问题一","问题二"][i],["异构异步观测下\n物理状态、上报\n机制与通信事件的\n动态耦合建模\n与表征","复杂运行工况下\n正常出力波动与\n通信异常的\n可辨识性与\n一致性判别"][i]),
            (303,["目标一","目标二"][i],["建立可由主站\n验证的正常耦合\n表征模型并完成\n跨工况独立评价","实现隐性缺报、\n内容失真与调控\n反馈错配的精准\n检测、解耦与定位"][i])]:
            rect(x,y,83,88,"#FFFBF1",D)
            txt(x+41.5,y+11,title,9.7,D,1)
            line(x+9,y+21,x+74,y+21,"#DFCB9D")
            txt(x+41.5,y+54,body,9.1)
        color=[B,T][i]
        rect(102,y,185,88,[PB,PT][i],color)
        txt(194.5,y+16,["研究内容一：信息物理耦合建模\n与多源数据联合表征","研究内容二：信息物理耦合约束下的\n通信异常检测方法"][i],9.5,color,1)
        cells=[["设备、通信\n与业务\n关联建模","物理驱动的\n异步遥测\n行为建模","调控交互与\n物理响应\n联合表征"],
               ["多测点动态\n关联遥测\n异常检测","调控闭环\n一致性交互\n异常检测","不完整观测\n下异常辨识\n与定位"]][i]
        for j,v in enumerate(cells):
            rect(106+j*60,y+34,57,48,W,color)
            txt(134.5+j*60,y+58,v,9)
    for x in (44.5,344.5):
        arrow(x,149,x,180,D,1.3,scale=9)
    rect(102,151,185,26,Y,D)
    txt(183,164,"联合表征、到达概率、\n量测区间与响应分布",8.8,K,1)
    arrow(260,153,260,175,D,1.6,scale=10)
    save("4-1")

def platform():
    start(196,True)
    rect(3,3,383,32,Y,D)
    for x,v in [(36,"共享仿真\n时钟"),(111,"辐照度与\n气象过程"),(227,"采集周期与死区配置\n2 s / 5 s / 10 s"),(344,"有功调控\n计划")]:
        txt(x,19,v,9,K,1)
    for x in (71,150,305):
        line(x,8,x,30,D)
    for x,w,fc,c,title,v in [
        (3,90,PB,B,"物理过程层","光伏出力模型\n配电网潮流计算"),
        (135,94,Y,D,"远动终端层","PV01   2 s\nPV02   5 s\nPV03  10 s"),
        (302,84,PT,T,"配电主站层","IEC 104报文解析\n遥测监测\n与有功发令")]:
        arrow(x+w/2,35,x+w/2,44,S)
        rect(x,45,w,76,fc,c)
        txt(x+w/2,56,title,9.8,c,1)
        line(x+6,66,x+w-6,66,c)
        txt(x+w/2,92,v,9)
    for x,X,u,d in [(93,135,"量测采集","生效限值"),(229,302,"IEC 104上行\n遥测/确认/回报","IEC 104下行\n指令/总召唤")]:
        txt((x+X)/2,59,u,8.6,B)
        arrow(x+1,75,X-1,75,B,1.3)
        arrow(X-1,91,x+1,91,T,1.3)
        txt((x+X)/2,106,d,8.6,T)
    txt(66,133,FORM,9.7,B)
    txt(200,133,"周期、越死区上报与限值执行",8.6,D)
    arrow(344,122,344,145,T)
    line(82,121,82,124,B,.8)
    line(82,124,145,124,B,.8)
    line(145,121,145,124,B,.8)
    arrow(126,124,126,145,B,.8,"--")
    for x,c,f,title,v in [(3,B,PB,"离线标注与核验","可用功率真值、报文生成时刻 $g_k$\n故障注入记录"),
                         (197,T,PT,"主站在线输入","主站可用时刻 $a_k$、协议报文\n会话与维护记录")]:
        rect(x,146,189,47,f,c)
        txt(x+94.5,156,title,9.5,c,1)
        txt(x+94.5,178,v,8.9)
    save("5-1")

def topology():
    start(193,True)
    for y,h,fc,title,c in [(3,52,PB,"物理层",B),(61,53,PT,"通信层",T),(120,70,Y,"事件层",D)]:
        rect(3,y,235,h,fc,fc)
        txt(9,y+9,title,9.1,c,1,"left")
    xs=[43,96,149,209]
    # Edge routing leaves the inter-layer gaps clear.
    for x,X in [(43,43),(96,43),(149,149),(209,209)]:
        line(x,40,X,82,S,.8)
    line(43,40,149,40,B,1)
    line(149,40,209,40,B,1,"--")
    line(43,82,149,82,T,1.2)
    for x,X in [(43,43),(43,96),(149,149),(149,209)]:
        line(x,82,X,143,S,.75)
    line(149,143,209,143,O,1.2,"--")
    ax.add_patch(FancyArrowPatch((209,82),(149,82),connectionstyle="arc3,rad=0.52",
                                color=T,lw=.95,ls="--",arrowstyle="-"))
    for x in (43,96,149,209):
        line(x,143,116,179,D,.8,":")
    for x,v in zip(xs,["本站逆变器","并网点","有功控制器","邻站逆变器"]):
        txt(x,24,v,8.5,B)
        dot(x,40,B,"o",9,W)
    for x,v in zip(xs,["远动终端","通信会话","测点/控制点","邻站遥测点"]):
        txt(x,97,v,8.5,T,bbox=dict(fc=PT,pad=.25,ec="none"))
        dot(x,82,T,"s",8,W)
    for x,v in zip(xs,["有功功率\n1001","电压量测","设定指令\n3001","设定值回报\n1006"]):
        txt(x,160,v,8.5,K,bbox=dict(fc=Y,pad=.12,ec="none"))
        dot(x,143,D,"D",7,W)
    dot(116,179,D,"o",7,D)
    txt(124,179,r"业务事件 $e_k$，可用时刻 $a_k$",8.7,K,0,"left")
    txt(159,11,"电气连接 / 地理邻近",8.6,B)
    txt(94,71,"共用终端",8.5,T)
    txt(312,13,"关联类型与作用",10.2,K,1)
    for y,c,fc,ls,name,desc in [
        (27,B,PB,"-","静态设备映射","确定量测归属"),
        (68,O,PO,"--","业务关联边","匹配候选指令"),
        (109,T,PT,"--","动态统计关联","选取跨站参照")]:
        rect(245,y,141,36,fc,fc)
        line(254,y+11,279,y+11,c,1.2,ls)
        txt(290,y+11,name,9.2,c,1,"left")
        txt(290,y+25,desc,8.6,K,0,"left")
    txt(316,159,"式（1）主站可用历史",8.9,K,1)
    txt(316,178,r"$\mathcal{H}_t:\ G_0,\ U(t),\ \{e_k:a_k\leq t\}$",9.5)
    save("5-2")

def generation():
    start(202)
    panel(5,9,"a","光伏出力变化与多机制触发")
    txt(382,9,"模拟示例",8.6,S,0,"right")
    f=lambda x: .88-.5/(1+np.exp(-(x-8)/.72))+.47/(1+np.exp(-(x-16)/1.84))
    t=np.linspace(0,25,501)
    p=chart(70,38,308,51,(0,25),(.22,1.04))
    p.set_xticks([0,5,10,15,20,25])
    p.set_yticks([.4,.8])
    txt(21,64,"有功功率\n(p.u.)",8.5)
    txt(38,97,"时间 / s",8.5)
    delta=.14
    times=[];types=[]
    for j in range(49):
        g=j*.5
        if g%6==0: typ=0
        elif g==21: typ=2
        elif abs(f(g)-f(times[-1]))>delta: typ=1
        else:continue
        times.append(g);types.append(typ)
    g=np.array(times)
    v=f(g)
    p.fill_between(np.r_[g,25],np.r_[v,v[-1]]-delta,np.r_[v,v[-1]]+delta,
                   step="post",color="#CBDEF3",lw=0)
    p.plot(t,f(t),color=B,lw=1.35)
    cols=[B,O,T]; marks=["o","o","D"]
    for i,(x,label) in enumerate([(17,"周期上报"),(98,"越死区主动上报"),(207,"总召唤响应")]):
        mask=np.array(types)==i
        p.plot(g[mask],v[mask],clip_on=False,ls="",marker=marks[i],ms=4,mew=1,mfc=W if i else B,mec=cols[i])
        dot(x,25,cols[i],marks[i],4.2,W if i else B)
        txt(x+8,25,label,8.6,K,0,"left")
    rect(289,21,14,8,"#CBDEF3","#CBDEF3",0)
    txt(311,25,r"死区带 $\pm\delta$",8.7,K,0,"left")
    panel(5,114,"b","报文生成时刻与主站可用时刻映射")
    for y,vv in [(133,"终端生成 $g_k$"),(165,"主站可用 $a_k$")]:
        txt(31,y,vv,8.6)
        arrow(69,y,384,y,S,.7)
    arrivals=np.maximum.accumulate(g+np.where(g==6,4.4,.55)-np.arange(len(g))*.5)+np.arange(len(g))*.5
    for k,(u,a) in enumerate(zip(g,arrivals)):
        x=70+308*u/25
        X=70+308*a/25
        c=cols[types[k]]
        arrow(x,136,X,162,c,.85,scale=5)
        dot(x,133,c,marks[types[k]],3.5,W if types[k] else c)
        dot(X,165,c,marks[types[k]],3.5,W if types[k] else c)
    txt(132,151,r"时延增大 $d_k$",8.7,B)
    txt(243,149,"集中到达",8.5,R)
    arrow(227,149,208,159,R,.7)
    rect(5,177,379,21,PB,PB)
    txt(194,187,r"式（3）  $a_l-a_k=(g_l-g_k)+(d_l-d_k)$",10,B)
    save("5-3")

def learning():
    start(193,True)
    for i,v in enumerate(["本测点历史","同站关联测点","邻站同类测点","调控指令与反馈"]):
        y=3+40*i
        rect(3,y,85,36,PB if i<3 else PT,"#BDD0DD")
        txt(45.5,y+9,v,8.7,B if i<3 else T,1)
        xs=np.array([11,19,34,46,56,72,81])
        if i<3:
            ys=y+25+5*np.sin(xs/12+i*.73)
            ax.plot(xs,ys,c=B,lw=.8)
            for x,z in zip(xs,ys):dot(x,z,B,"o",2.7)
        else:
            line(10,y+26,82,y+26,T)
            for x,m in zip([17,43,74],["s","D","o"]):dot(x,y+26,T,m,5)
        arrow(88,y+18,103,y+18,B if i<3 else T)
    rect(104,3,149,156,Y,D)
    txt(178,14,r"目标对象与查询条件 $\mathbf{q}$",9.4,K,1)
    arrow(178,23,178,32,D)
    rect(111,33,135,34,W,D)
    txt(178,42,r"构图前屏蔽  $\rho_r\in\{0,1\}$",8.8)
    for i,on in enumerate([0,1,1,1]):
        x=126+i*28
        rect(x,52,19,10,T if on else L,T if on else S,5)
        dot(x+(14 if on else 5),57,W,"o",5,W)
    arrow(178,68,178,76,D)
    rect(111,77,135,33,PB,B)
    txt(178,86,"按关系动态图聚合",9.1,B,1)
    txt(178,101,r"注意力权重 $\alpha_{rk}$   式（4）",8.7)
    arrow(178,111,178,119,D)
    rect(111,120,135,33,PT,T)
    txt(178,129,r"共享映射 $F_\theta$   式（5）",8.9,T,1)
    txt(178,144,r"联合表征 $\mathbf{z}_{ij}^{\boldsymbol{\rho}}(u)$",9.3)
    line(246,135,262,135,D)
    line(262,27,262,135,D)
    x=np.linspace(0,1,33)
    for i,(title,sub) in enumerate([("报文到达概率",r"$q_{ij}(u,h)$  式（6）"),
                                      ("量测正常分位数",r"$[L^{\boldsymbol{\rho}},U^{\boldsymbol{\rho}}]$"),
                                      ("调控响应分布",r"$h_{ld}$ / $S_l(C)$  式（7）")]):
        y=3+i*54
        c=[B,T,D][i]
        arrow(262,y+24,270,y+24,c)
        rect(271,y,115,48,W,c)
        txt(328,y+8,title,9,c,1)
        txt(328,y+21,sub,8.8)
        X=288+x*80
        line(287,y+43,370,y+43,S,.55)
        line(287,y+29,287,y+43,S,.55)
        if i==0:
            ax.step(X,y+43-13*(1-np.exp(-5*x*x)),where="post",color=B,lw=1.2)
        if i==1:
            z=y+36-3*np.sin(7*x)
            ax.fill_between(X,z-3,z+3,color="#AFE0CE")
            ax.plot(X,z,color=T,lw=1)
        if i==2:
            h=np.array([[.05,.18,.36,.14,.04],[.03,.08,.12,.2,.07]])
            for j in range(5):
                q=y+43
                for a,cc in zip(h[:,j],[B,T]):
                    rect(291+16*j,q-22*a,10,22*a,cc,W,0,.2)
                    q-=22*a
            ax.plot(np.arange(5)*16+296,y+43-13*np.cumprod(1-h.sum(0)),c=O,lw=1)
    rect(3,164,383,26,"#F4F7FB",L)
    txt(194,177,r"在线因果约束：预测未到报文仅用 $\mathcal{H}_{u^-}$，核验已到量测排除待检值及其派生特征",8.6)
    save("5-4")

def replay():
    start(183)
    panel(4,10,"a","多视角分位数与疑似重放")
    panel(206,10,"b","分组掩码下的区间与偏离得分")
    line(200,3,200,179,L)
    t=np.arange(0,30.01,.05)
    ref=.79+.035*np.sin(.8*t)+.015*np.cos(2.2*t)-.38*np.exp(-((t-18)/3)**2)
    span=.063+.017*np.cos((t-18)*.8)
    test=(t>=13)&(t<=23)
    obs=ref.copy()
    obs[test]=np.interp(t[test]-10,t,ref)
    k=np.searchsorted(t,18)
    v=obs[k]
    p=chart(30,49,161,100,(0,30),(.2,1))
    p.set_xticks([0,10,20,30]);p.set_yticks([.2,.4,.6,.8,1])
    p.axvspan(13,23,color=PO)
    p.fill_between(t,ref-span,ref+span,color="#BCD6F0")
    p.plot(t,ref,c=B,lw=1.1)
    p.plot(t[test],obs[test],c=R,ls="--",lw=1.2)
    pick=test&(obs>ref+span)&(np.arange(len(t))%20==0)
    p.plot(t[pick],obs[pick],"o",mec=R,mfc=W,ms=3.2,mew=.85)
    p.axvline(18,c=S,lw=.65,ls=":")
    p.plot(18,v,"D",mfc=W,mec=O,ms=4.6,zorder=5)
    txt(105,173,"时间 / min",8.7)
    line(11,27,23,27,B,1.4);txt(28,27,"正常轨迹",8.6,K,0,"left")
    line(82,27,96,27,R,1.2,"--");txt(102,27,"疑似重放",8.6,K,0,"left")
    txt(9,40,"功率 (p.u.)",8.5,K,0,"left")
    rect(81,36,14,7,"#BCD6F0","#BCD6F0",0)
    txt(101,40,r"关联区间 $[L^{\boldsymbol{\rho}},U^{\boldsymbol{\rho}}]$",8.5,K,0,"left")
    txt(294,30,f"18 min 待检读数  {v:.2f} p.u.",9,R,1)
    X=lambda w:216+(w-.2)*180
    line(X(v),50,X(v),147,R,.75,"--")
    for j,(name,lo,hi) in enumerate([("仅本测点历史",.68,.88),("仅同站与邻站",ref[k]-span[k],ref[k]+span[k]),("全部可用记录",.49,.71)]):
        score=max(lo-v,v-hi,0)/max(hi-lo,.001)
        y=66+j*36
        col=T if score==0 else R
        txt(213,y-16,name,8.7,K,0,"left")
        txt(383,y-16,r"$s_{\mathrm{val}}^{\boldsymbol{\rho}}=$"+f"{score:.2f}",9.3,col,0,"right")
        line(216,y,360,y,L)
        line(X(lo),y,X(hi),y,B,4)
        for xx in [lo,hi]:line(X(xx),y-5,X(xx),y+5,B,1)
        dot(X(v),y,col,"D",5,W)
    line(216,149,360,149,S)
    for val in [.2,.4,.6,.8,1]:
        txt(X(val),157,f"{val:.1f}",8.5)
    txt(295,173,"有功功率 (p.u.)    式（9）示例",8.6)
    save("5-5")

def waiting():
    start(198)
    panel(4,9,"a","站内混合事件流与指令等待阶段")
    txt(382,9,"示例：确认先到",8.6,S,0,"right")
    x0=92
    x1=157
    end=378
    rect(x0,20,x1-x0,69,PB,PB,0)
    rect(x1,20,end-x1,69,PO,PO,0)
    txt((x0+x1)/2,28,"① 等首个响应",8.5,B,1)
    txt(269,28,"② 等待设定值回报",8.9,R,1)
    for y,v in zip([44,62,80],["指令与确认 3001","设定值回报 1006","实际有功功率 1001"]):
        txt(86,y,v,8.5,K,0,"right")
        arrow(x0,y,end,y,S,.55,scale=4.5)
    for x in [x0,x1]:
        line(x,35,x,90,B,.7,":")
    dot(x0,44,B,"s",5,B)
    dot(x1,44,B,"D",5)
    txt(101,43,"发令",8.6,B,0,"left",bbox=dict(fc=PB,ec="none",pad=.2))
    txt(165,43,"肯定确认",8.6,B,0,"left",bbox=dict(fc=PO,ec="none",pad=.2))
    txt(268,61,"尚未收到本次指令的回报",8.7,R,1,bbox=dict(fc=PO,ec="none",pad=.5))
    for x in np.arange(104,end,32):dot(x,80,T,"o",4,T)
    panel(4,102,"b","阶段等待得分")
    txt(254,102,r"$s_{\mathrm{wait}}(l)=-\log S_l(C)$    式（10）",9.5)
    scores=-np.log(np.cumprod(1-np.array([.13,.22,.35,.45,.5,.49])))
    bounds=np.linspace(x1,end,7)
    for i,xx in enumerate(bounds):
        line(xx,115,xx,170,L,.7,"--")
        if i<6:txt((xx+bounds[i+1])/2,179,r"$J_{"+str(i+1)+"}$",9.6)
    arrow(x0,170,x0,113,S,.7)
    arrow(x0,170,385,170,S,.7)
    txt(45,132,"等待得分",8.8,K,1)
    txt(45,152,"阶段二",8.7,S)
    Y0=lambda v:170-16*v
    for i in range(4):txt(83,Y0(i),str(i),8.5)
    threshold=1.8
    line(x1,Y0(threshold),end,Y0(threshold),O,1,"--")
    txt(208,131,"校准预警阈值",8.6,R)
    ax.step(bounds,Y0(np.r_[0,scores]),where="post",c=B,lw=1.45)
    j=np.where(scores>threshold)[0][0]+1
    dot(bounds[j],Y0(scores[j-1]),R,"o",5,R)
    txt(277,119,"首次越阈",8.6,R,1)
    arrow(302,119,bounds[j]-4,Y0(scores[j-1])-1,R,.8)
    txt(194,192,"周期遥测不重置指令等待时间，完整无响应区间结束后更新得分",8.6)
    save("5-6")

def ambiguity():
    start(183)
    panel(4,10,"a","低可用功率下的观测等价")
    panel(201,10,"b","增加观测后的相容候选集")
    line(195,4,195,179,L)
    txt(98,31,FORM,9.6)
    p=chart(33,50,151,99,(0,12),(20,93))
    p.set_xticks([0,4,8,12]);p.set_yticks([20,40,60,80])
    p.axvline(4,c=S,lw=.75,ls=":")
    p.plot([0,12],[80,80],c=S,lw=1.15,ls="--")
    p.plot([4,12],[60,60],c=T,lw=1.4,ls="--")
    p.plot([0,12],[40,40],c=B,lw=1.6)
    p.plot([4],[60],"D",mfc=W,mec=T,ms=4)
    txt(32,43,"功率 / kW",8.5,S,0,"left")
    txt(84,42,"发令",8.5,K,0,"left")
    p.text(8.4,87,"原限值 80 kW",fontsize=8.5,color=S,fontproperties=FP[style,False],ha="center",va="center")
    p.text(8.4,67,"新限值 60 kW",fontsize=8.5,color=T,fontproperties=FP[style,False],ha="center",va="center")
    p.text(6,30,"可用功率与出力均为40 kW",fontsize=8.5,color=B,fontproperties=FP[style,True],ha="center",va="center",bbox=dict(fc=W,ec="none",pad=.2))
    txt(107,174,"时间 / min",8.7)
    txt(293,29,r"观测集 $A$ 扩大，$\mathcal{K}_A(o_A)$ 收缩   式（11）",8.7)
    for j,(title,desc,fc,c) in enumerate([
        ("仅功率记录","低光照下，更新与未更新均相容",PB,B),
        ("增加可信且唯一归属的回报1006","排除未收令，核实终端报告限值",Y,D),
        ("增加高光照时段独立参照","核查实际执行，定位偏差环节",PT,T)]):
        y=42+j*49
        rect(201+j*9,y,184-18*j,39,fc,c,2)
        txt(293,y+11,title,8.6,c,1)
        txt(293,y+27,desc,8.6)
        if j<2:arrow(293,y+40,293,y+48,S,.7)
    save("5-7")

if __name__ == "__main__":
    overview()
    platform()
    topology()
    generation()
    learning()
    replay()
    waiting()
    ambiguity()
