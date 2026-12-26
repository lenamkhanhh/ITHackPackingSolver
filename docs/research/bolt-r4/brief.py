"""Five-page technical brief, vector plots from local CSV and garment vertices."""
from pathlib import Path
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
import csv, json, os, math
import fitz
root=Path(__file__).resolve().parent
fontdir=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"
for name,f in [("R","segoeui.ttf"),("S","seguisb.ttf"),("B","segoeuib.ttf")]:
    pm.registerFont(TTFont(name,str(fontdir/f)))
out=root/"output"/"pdf";out.mkdir(exist_ok=True,parents=True)
fig=root/"figures";fig.mkdir(exist_ok=True)
tmp=root/"tmp"/"pdfs";tmp.mkdir(exist_ok=True,parents=True)
path=out/"BOLT_THUAT_TOAN.pdf"
c=canvas.Canvas(str(path),pagesize=A4,invariant=1)
c.setTitle("BOLT | Tối ưu cho cả đơn hàng")
c.setAuthor("BOLT | Phân tích thuật toán")
W,H=A4;M=40;E=W-M;B=E-M
ink="#152C43";mut="#4E6277";blue="#1364A8";teal="#007769";orange="#B25714";red="#BD3F43";rule="#CEDBE4";wash="#F0F5F8";white="#FFFFFF";light="#DDE9F0"
def color(x):return HexColor(x)
def line(x,y,u,v,col=rule,lw=.6,dash=()):
    c.setStrokeColor(color(col));c.setLineWidth(lw);c.setDash(dash)
    c.line(x,H-y,u,H-v);c.setDash([])
def box(x,y,w,h,col):
    c.setFillColor(color(col));c.rect(x,H-y-h,w,h,fill=1,stroke=0)
def dot(x,y,r,col):
    c.setFillColor(color(col));c.circle(x,H-y,r,fill=1,stroke=0)
def txt(x,y,s,size=10.5,font="R",col=ink,align="l",limit=None):
    s=str(s);width=pm.stringWidth(s,font,size)
    if limit and width>limit+.25:print("WIDE",round(width-limit),s)
    if align=="r":x-=width
    if align=="c":x-=width/2
    assert x>=12 and x+width<W-12,(x,s)
    c.setFont(font,size);c.setFillColor(color(col));c.drawString(x,H-y,s)
def link(x,y,s,url):
    txt(x,y,s,8.3,"S",blue)
    c.linkURL(url,(x,H-y-1,x+pm.stringWidth(s,"S",8.3),H-y+9),relative=0,thickness=0)
def flow(y,s,x=M,w=B,sz=10.8,dy=15.3,font="R",col=ink,bottom=None):
    cur=""
    for item in s.split():
        new=(cur+" "+item).strip()
        if pm.stringWidth(new,font,sz)>w and cur:
            txt(x,y,cur,sz,font,col);cur=item;y+=dy
        else:cur=new
    if cur:txt(x,y,cur,sz,font,col)
    if bottom and y>bottom:print("TALL",y,bottom,s[:20])
    return y
def header(n,tag,title):
    txt(M,38,"BOLT",12,"B",blue)
    txt(M+47,38,"/    CHUNG KẾT IT HACKATHON 2026",8.8,"S",mut)
    txt(E,38,tag.upper(),9,"B",mut,"r")
    line(M,49,E,49,ink,.85)
    txt(M,85,title,22,"B",ink,limit=B)
    line(M,792,E,792,rule,.7)
    txt(M,810,"BOLT   /   Phân tích thuật toán     •     26.12.2026",8.5,"S",mut)
    txt(E,810,f"{n:02d}   /   05",9,"B",mut,"r")
def section(y,s):txt(M,y,s,13.1,"B",ink,limit=B)
def table(top,heads,rows,ws,rowh=26,align="",boldend=False,sz=10):
    assert abs(sum(ws)-B)<1
    box(M,top,B,rowh,ink)
    for i,row in enumerate([heads]+rows):
        if i and i%2==0:box(M,top+i*rowh,B,rowh,wash)
        x=M
        for j,(s,w) in enumerate(zip(row,ws)):
            side=align[j] if j<len(align) else ("l" if not j else "r")
            heavy=not i or (boldend and i==len(rows))
            s1=sz if i else sz-.4
            txt(x+8 if side=="l" else x+w-8 if side=="r" else x+w/2,top+(i+.5)*rowh+s1*.33,s,s1,"B" if heavy else "R",white if not i else ink,side,w-13)
            x+=w
    y=top+(len(rows)+1)*rowh
    line(M,y,E,y)
    return y
def num(x,n=2):return f"{float(x):.{n}f}".replace(".",",")
def data(f):return list(csv.DictReader((root/f).open(encoding="utf-8-sig")))
repo="https://github.com/lenamkhanhh/ITHackPackingSolver/blob/"
source="https://docs.google.com/document/d/1BrpsByQTJB5BOQNtbVwdt5wnYKi7borzgIzL2y0qc6k/edit?tab=t.0"
def footer(y,links):
    x=M
    for s,url in links:
        link(x,y,s,url);x+=pm.stringWidth(s,"S",8.3)+19
    assert x<E+20
def one():
    header(1,"Điểm xuất phát","Nên dành thời gian cho sơ đồ nào?")
    flow(111,"Rút 10 mm trên một sơ đồ trải 190 lớp tiết kiệm 1,9 m vải. Cùng mức cải thiện ấy trên sơ đồ chỉ trải hai lớp tiết kiệm 2 cm. Vì vậy, BOLT nên ưu tiên bước giúp cả đơn tiết kiệm nhiều vải nhất.",bottom=151)
    section(183,"Hiệu suất theo mã và quyền xoay")
    txt(M,201,"Mỗi dòng gộp hai seed. Ba cột số ghi phần trăm diện tích vải được sử dụng.",9.5,"R",mut)
    rows=data("ten.csv")
    xs=(440,492,E-5);labels=("Một chiều","Theo bộ","Tự do");cols=(blue,orange,teal)
    def X(v):return 173+(v-75)*13.7
    for t in (75,80,85,90):
        x=X(t);line(x,232,x,485,rule,.6);txt(x,223,str(t)+"%",8.6,"S",mut,"c")
    txt(M,223,"Mã hàng",9.4,"B",mut)
    for x,t,cl in zip(xs,labels,cols):txt(x,223,t,8.7,"B",cl,"r")
    for j,a in enumerate(rows):
        y=244+j*25.8
        if j==3:line(M,y-14,E,y-14,rule,.8)
        txt(M,y+3,a["case"],9.5,"B" if j<3 else "R")
        vs=[float(a[k]) for k in ("one_way","bundle_one_way","free_180")]
        line(X(min(vs)),y,X(max(vs)),y,"#A5B8C7",1.4)
        for i,(x,cl,v) in enumerate(zip(xs,cols,vs)):
            m=X(v)
            if i==0:dot(m,y,3.25,cl)
            elif i==1:box(m-2.7,y-2.7,5.4,5.4,cl)
            else:
                c.setStrokeColor(color(cl));c.setLineWidth(1.4);c.setFillColor(color(white));c.circle(m,H-y,3.0,fill=1,stroke=1)
            txt(x,y+3,num(v),9.7,"S",cl,"r")
    line(M,494,E,494,ink,.8)
    txt(M,511,"Gộp theo diện tích",10,"B")
    for x,v,cl in zip(xs,[83.6950687076033,85.63314060399611,86.71627725722053],cols):txt(x,511,num(v),10,"B",cl,"r")
    section(548,"Từ 85,33% lên 86% cần bớt 247,05 m²")
    flow(569,"Ba mã đầu bảng chiếm 31,34% vải dùng và 38,93% vải thừa. Nếu cả ba cùng giảm 2,5% lượng vải ở cả ba chế độ, kết quả gộp sẽ xấp xỉ 86%. Để lên 88% cần tiết kiệm tới 961,88 m² trên cùng mẫu.",bottom=612)
    line(M,627,E,627)
    flow(650,"Điều kiện đo",sz=11,font="B",col=blue)
    flow(669,"Dữ liệu từ bản max bf8bcfd, 4 CPU, 240 giây, góc gốc 0°, 10 mã × 3 chế độ × 2 seed. Khi tính số m² cần giảm, lấy trung bình lượng vải của hai seed. Đây là mốc lịch sử trên mẫu công khai. Mỗi chế độ do người dùng chọn.",sz=10.2,dy=14.7,col=mut,bottom=716)
    flow(735,"Đề ưu tiên số bài hợp lệ, sau đó hiệu suất gộp. Nếu tổng vải chênh không quá 1 cm thì xét thời gian.",sz=9.5,col=mut,bottom=753)
    footer(775,[("Đề chính thức, mục 6–7",source),("120 dòng gốc, gồm hai chính sách chọn góc",repo+"79c0849/finals_core/results/bench_max_gha_10x3x2.json")])
    c.showPage()
def two():
    header(2,"Lập kế hoạch cắt","Hai sơ đồ bù nhau trên mã 44720")
    flow(110,"Đơn hàng cần 160 S, 160 M, 125 L và 85 XL. Mỗi dòng dưới cho biết một lớp cắt được bao nhiêu sản phẩm của từng cỡ. Chiều dài của dòng được nhân với tổng số lớp sử dụng.",bottom=149)
    table(166,["Sơ đồ","S","M","L","XL","Dài mỗi lớp (m)","Lớp cũ","Lớp mới"],[
        ["A",2,2,1,0,"6,398502",80,38],["B",0,0,0,5,"7,754257",14,0],["C",0,0,3,1,"5,879399",15,1],
        ["D",0,1,2,1,"5,499260",0,42],["E",2,1,0,1,"5,250868",0,42]],
        [64,36,36,36,36,126,84,B-418],26,"lccccrrr")
    section(357,"Vì sao thử riêng từng sơ đồ sẽ bỏ lỡ cơ hội?")
    flow(380,"A, B và C luôn cắt ra số S bằng số M. D làm dư một M so với S trên mỗi lớp, còn E làm dư một S. Chỉ thêm một trong hai thì không thể dùng nó mà vẫn cân bằng đơn. Dùng chúng cùng nhau lại giải quyết được phần chênh.",bottom=425)
    for y,label,seq in [(462,"Rút ra",["A","A","A","B","C"]),(506,"Thay bằng",["D","E","D","E","D","E"])]:
        txt(M,y,label,10.5,"S")
        for j,k in enumerate(seq):
            x=121+j*36
            cl=dict(A="#2568A1",B="#655194",C="#935235",D="#117764",E="#AA470E")[k]
            box(x,y-17,30,24,cl);txt(x+15,y-1,k,10.6,"B",white,"c")
        txt(353,y,"6 S  +  6 M  +  6 L  +  6 XL",10.2,"S",ink)
    line(M,533,E,533)
    flow(555,"Lặp phép đổi 14 lần. Hai kế hoạch đều cho đúng số sản phẩm từng cỡ.",font="S",sz=10.7)
    txt(M,597,"708,631 m",21,"B",mut)
    txt(205,597,"700,528 m",21,"B",blue)
    txt(E,597,"Giảm 8,103 m",19,"B",teal,"r")
    txt(M,614,"Kế hoạch ban đầu",9.5,"R",mut);txt(205,614,"Dùng cặp D và E",9.5,"R",mut)
    flow(648,"Ngưỡng hòa vốn",font="B",sz=11,col=blue)
    flow(668,"Tổng chiều dài D và E phải dưới 10,943054 m. Hai sơ đồ đo được dài 10,750128 m, nên tiết kiệm 0,192926 m mỗi cặp. Với 42 cặp, mức giảm là 8,102892 m.",sz=10.2,dy=14.5,bottom=705)
    flow(722,"Tính lại từ các lượt cũ ở chế độ tự do. D lấy từ lượt một chiều, E từ lượt mỗi bộ một chiều. Mức tiết kiệm này giả định đã có cả hai bố cục trong kho.",sz=9.7,dy=13.6,col=mut,bottom=757)
    footer(775,[("Dữ liệu R3",repo+"da390e2/finals_core/results/bench_demo_fast_r3.json"),("Song & Bennell, sinh cột","https://eprints.soton.ac.uk/352258/"),("Nunes và cộng sự, lập kế hoạch","https://onlinelibrary.wiley.com/doi/10.1111/itor.70286")])

    c.showPage()
def three():
    header(3,"Đối chứng","Nếu chưa biết chiều dài thì chọn thế nào?")
    flow(110,"Từ mỗi kế hoạch R3, máy được đề xuất tối đa hai tỷ lệ cỡ mới. Máy chỉ thấy chiều dài các sơ đồ đang dùng. Chọn xong, ta mở số đo cũ của hai tỷ lệ ấy và tính lại số lớp để hoàn tất đơn.",bottom=149)
    section(180,"Số mét vải tiết kiệm trên 30 trường hợp")
    txt(M,200,"10 mã × 3 chế độ. Kho cho phép dùng lại sơ đồ có quy tắc xoay chặt hơn.",9.6,"R",mut)
    for i,(k,v,count) in enumerate([("Theo tỷ lệ đơn",16.837,8),("Theo lượng vải liên quan",10.6826,5),("Chọn hai lần riêng lẻ",16.944,14),("Chọn cùng lúc một cặp",22.8713,11),("Biết trước chiều dài",41.3171,21)]):
        y=238+32*i
        txt(M,y,k,10.2,"S")
        cl=teal if i==3 else blue if i==2 else "#90A5BA"
        box(185,y-10,5.6*v,12,cl);txt(192+5.6*v,y,num(v)+" m",10,"B",ink)
        txt(E,y,str(count)+" / 30",10,"S",ink,"r")
    txt(E,219,"Ca giảm > 1 cm",8.6,"S",mut,"r")
    line(M,386,E,386)
    flow(406,"Dòng cuối cho thấy mức tốt nhất nếu biết trước kết quả. Đây là cách tính lại trên kho từng thắng, nơi danh sách ứng viên đã có lợi thế. Số mét dùng để minh họa. Điểm chính thức gộp theo diện tích.",sz=9.8,dy=14,col=mut,bottom=446)
    section(475,"Một mã có thể đảo chiều kết luận trên R3")
    table(493,["So chọn cặp với chọn riêng","Chênh lệch diện tích tiết kiệm"],[
        ["Cả mười mã","+8,84 m²"],["Bỏ riêng 44720","−3,75 m²"],["Khoảng tin cậy 95%","−11,16 đến +38,30 m²"]],[265,B-265],26)
    flow(623,"Đổi sang nền R3.1, chọn cặp tiết kiệm 24,62 m, chọn riêng tiết kiệm 24,85 m. Vì lợi thế không lặp lại, chỉ nên mở lượt thử cặp khi có bằng chứng hai tỷ lệ bù nhau, như ví dụ ở trang 2.",bottom=671)
    flow(697,"Cách đo",font="B",sz=10.8,col=blue)
    flow(716,"Lấy mẫu lại 10.000 lần theo mã, giữ ba chế độ đi cùng nhau. Hai bộ chọn dùng cùng số lượt nhưng chi phí mỗi sơ đồ khác nhau. Khi thử trong BOLT phải giới hạn tổng thời gian như nhau.",sz=9.9,dy=14,col=mut,bottom=755)
    footer(775,[("Kho R3",repo+"da390e2/finals_core/results/bench_demo_fast_r3.json"),("Bộ dự báo chiều dài",repo+"dfee529/finals_core/optimizer.py#L54-L93")])
    c.showPage()

def garment(x,y,size,r,tag,title):
    arr=r[tag];cap=r["rec"]["W"];scale=size/1920
    txt(x,y,title,10,"B")
    y+=15
    L=max(max(v[0] for v in p) for p in arr)
    box(x,y,L*scale,cap*scale,"#EEF2F5")
    for j,pts in enumerate(arr):
        p=c.beginPath()
        for i,(u,v) in enumerate(pts):
            (p.moveTo if i==0 else p.lineTo)(x+scale*u,H-y-scale*(cap-v))
        p.close()
        c.setFillColor(color(["#205991","#E4932C","#048579","#C85961","#478AC0","#824D8A","#347366","#BA5F22"][j]))
        c.setStrokeColor(color(white));c.setLineWidth(.62);c.drawPath(p,stroke=1,fill=1)
    for x0 in [x,x+L*scale]:line(x0,y,x0,y+cap*scale,ink,.5)
    if tag=="compact":
        gx=x+r["audit"]["target"]*scale
        line(gx,y-4,gx,y+cap*scale+5,white,2)
        line(gx,y-4,gx,y+cap*scale+5,ink,1,[3,2])
    txt(x,y+cap*scale+19,("1."+num(L-1000))+" mm",12,"B",teal if tag=="compact" else ink)
def four():
    header(4,"Hình học","Tám mảnh lớn đã chiếm bao nhiêu vải?")
    flow(111,"Mã 9968, một bộ S và một bộ M có 40 mảnh. Ta lấy bốn loại mảnh lớn nhất của từng cỡ, giữ nguyên hướng rồi so hai cách ghép. Hai hình cùng tỷ lệ, cùng khổ 1.390 mm.",bottom=149)
    r=next(z for z in json.loads((root/"layouts.json").read_text(encoding="utf8")) if z["rec"]["case"]=="9968" and z["rec"]["pair"]=="S+M")
    garment(M,170,246,r,"old","A    Hai dải đặt nối tiếp")
    garment(309,170,246,r,"compact","B    Dịch sát rồi ép từng mảnh")
    flow(406,"Nét đứt ở hình B là mốc 1.832,61 mm. Muốn riêng cặp S+M đạt mức 76,62% của cả đơn một chiều, cả 40 mảnh phải nằm bên trái nét này.",sz=10.1,dy=14.5,col=mut,bottom=438)
    section(473,"Sau khi ép, tám mảnh vẫn dài hơn mốc 48,31 mm")
    flow(496,"Ngay cả khi 32 mảnh còn lại lấp vừa mọi khoảng trống, bố cục này vẫn vượt mốc. Muốn rút ngắn thêm phải thay cách ghép hoặc thử tỷ lệ cỡ khác. Khi ra quyết định, máy dùng mức hòa vốn của cả kế hoạch vì một sơ đồ hiệu suất thấp hơn vẫn có thể giúp cắt đủ đơn.",sz=10.5,bottom=548)
    table(569,["Phép kiểm trên mười mã","Kết quả"],[
        ["Nhóm bốn mảnh vừa khổ nhờ lồng biên khi hộp bao tràn","196 / 1.348"],
        ["Cặp cỡ rút được chiều dài khi xếp đủ tám mảnh lớn","10 / 60"],
        ["Ví dụ có thể ghép sát hơn khi dịch hai dải","8 / 10"],
        ["Ví dụ rút thêm ít nhất 5 mm khi tháo rồi đặt lại tối đa hai mảnh","1 / 10"]],[410,B-410],24,sz=9.8)
    flow(718,"Đây là thử nghiệm hình học trên nhóm nhỏ. Sau khi xếp bù đủ đơn theo hàng, 40 lượt kiểm đều hợp lệ. Chưa có đối chứng trên cùng thời gian với BOLT.",sz=9.9,dy=14,col=mut,bottom=750)
    footer(775,[("Kho hình BTC","https://github.com/miqua2308/dataset-FinalHackathon"),("Khoảng cấm","https://per.austrin.se/icpc/finals2015solutions.pdf#page=6"),("Đồ thị ràng buộc","https://publications.csail.mit.edu/lcs/pubs/pdf/MIT-LCS-TR-486.pdf#page=17")])
    c.showPage()
def five():
    header(5,"Kế hoạch triển khai","Ba thay đổi cần đo riêng")
    flow(111,"Dùng bản 0ea8137 để so hai bản Spyrrow. Giữ hệ trục gốc, kiểm số lượng từng cỡ, lưu ba kế hoạch khác nhau khi khả thi. Claude đã thử ép hai kế hoạch cùng lúc và xếp hạng theo dự báo. Cả hai đều thua R3.1.",bottom=154)
    for y,i,title,body,gate in [
       (189,"01","Đo bản Spyrrow tăng tốc trên cả đơn","Với hai luồng, bản tăng tốc thử được gấp 1,90 lần số vị trí mỗi giây. Trên 80 cặp sơ đồ 12 giây, hiệu suất tăng 0,567 điểm phần trăm. Cần đo cả đơn trên CPU thi để biết mức cải thiện còn lại sau khi tính số lớp và kiểm kết quả.","Hai tiến trình riêng, cùng 240 giây. Kiểm đường dẫn module vì cả hai đều ghi 0.10.0."),
       (335,"02","Đổi cách chia hướng của từng bộ","Quay cả sơ đồ 180° sẽ hoán đổi số bộ xuôi và ngược mà chiều dài không đổi. Với tối đa bốn lượt mỗi sơ đồ, cách chọn mới tăng từ 82 lên 146 kiểu phân biệt trên 39 sơ đồ R3.1. Chỉ áp dụng khi được phép quay cả bộ, không có khóa riêng.","Đo trên mười mã ở chế độ mỗi bộ một chiều. Giữ nguyên số lượt và thời gian."),
       
       (480,"03","Dành thời gian cho sơ đồ tiết kiệm nhiều vải nhất","Rút ngắn 1 mm trên sơ đồ trải 190 lớp giúp tiết kiệm 190 mm vải. Sau mỗi lượt ép, nhân chiều dài vừa giảm với số lớp rồi chia cho thời gian đã dùng. Khi mức tiết kiệm mỗi giây giảm, thử chuyển sang sơ đồ khác.","So với lịch cũ trước khi thử ép bằng đồ thị ở trang 4. Tính cả thời gian kiểm.")]:
        txt(M,y,i,13.5,"B",blue);txt(M+34,y,title,13.3,"B")
        flow(y+23,body,x=M+34,w=B-34,sz=10.45,dy=14.6,bottom=y+79)
        flow(y+103,gate,x=M+34,w=B-34,sz=9.55,dy=13.3,font="S",col=teal,bottom=y+119)
        line(M,y+124,E,y+124)
    section(637,"Khi nào mới đưa vào bản chính?")
    flow(659,"Không mất ca hợp lệ, tiết kiệm vải trên nhiều mã ở cùng ngân sách, và không có ca tụt mạnh chưa giải thích được. Chạy xác nhận trên hai seed, rồi thử thêm họ rập khác và đơn có số lượng không cùng chia hết cho 5.",bottom=712)
    flow(735,"Gói nghiên cứu có mã Python, bảng CSV và kế hoạch đối chứng. Chưa thay bộ giải hay checker của đội.",sz=9.7,dy=14,col=mut,bottom=759)
    footer(775,[("Bản tăng tốc",repo+"0ea8137/engine/README.md"),("Mã đổi tỷ lệ",repo+"878b3f3/bolt_final_26/hybrid.py"),("Bài báo Sparrow","https://arxiv.org/html/2509.13329v1")])
    c.showPage()
for f in (one,two,three,four,five):f()
c.save()
pdf=fitz.open(path)
assert len(pdf)==5
for index,page in enumerate(pdf):
    assert "�" not in page.get_text()
    page.get_pixmap(matrix=fitz.Matrix(1,1)).save(tmp/f"p{index+1}.png")
for name,i,lo,hi in [("efficiency",0,160,528),("geometry",3,156,445)]:
    pdf[i].get_pixmap(matrix=fitz.Matrix(3,3),clip=fitz.Rect(30,lo,W-30,hi)).save(fig/(name+".png"))
print(path)
