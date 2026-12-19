from pathlib import Path
import xml.etree.ElementTree as ET
from reportlab.lib import colors
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent
W, H = 910, 450
N, E = {}, []

def node(id, title, x, y, w, h, kind="entity", key=False):
    N[id] = title, x, y, w, h, kind, key

def attr(parent, key, x, y, width=92, primary=False):
    ident = parent + "_" + key
    node(ident, key, x, y, width, 26, "attr", primary)
    E.append((parent, ident, ""))

def relation(id, label, x, y, a, b, left, right, w=104):
    node(id, label, x, y, w, 44, "rel")
    E.extend([(a, id, left), (id, b, right)])

node("patient", "Patient", 145, 105, 112, 38)
node("doctor", "Doctor", 780, 105, 112, 38)
node("visit", "Visit", 455, 105, 112, 38)
node("vs", "Visit Symptom", 295, 260, 125, 38)
node("rx", "Prescription", 615, 260, 125, 38)
node("symptom", "Symptom", 295, 385, 110, 38)
node("med", "Medication", 615, 385, 110, 38)
relation("attends", "attends", 300, 105, "patient", "visit", "1", "N")
relation("conducts", "conducts", 615, 105, "visit", "doctor", "N", "1")
relation("records", "records", 340, 184, "visit", "vs", "1", "N")
relation("issues", "issues", 570, 184, "visit", "rx", "1", "N")
relation("is", "identifies", 295, 325, "vs", "symptom", "N", "1")
relation("uses", "uses", 615, 325, "rx", "med", "N", "1")
attr("patient", "patient_id", 53, 38, 85, True)
attr("patient", "first_name", 145, 38, 85)
attr("patient", "last_name", 238, 38, 85)
attr("patient", "dob", 110, 166, 78)
attr("doctor", "doctor_id", 730, 38, 85, True)
attr("doctor", "doctor_name", 830, 38, 98)
attr("doctor", "specialty", 820, 165, 88)
attr("visit", "log_id", 345, 38, 75, True)
attr("visit", "created_at", 439, 38, 98)
attr("visit", "has_assessment", 555, 38, 113)
attr("vs", "log_id", 100, 230, 81, True)
attr("vs", "position", 100, 285, 81, True)
attr("rx", "log_id", 770, 218, 84, True)
attr("rx", "position", 824, 258, 84, True)
attr("rx", "dosage", 824, 303, 84)
attr("rx", "refills", 757, 340, 84)
attr("symptom", "symptom_id", 133, 367, 104, True)
attr("symptom", "symptom_name", 130, 418, 117)
attr("med", "medication_id", 780, 389, 115, True)
attr("med", "medication_name", 784, 431, 130)

def map_points(a, b):
    def boundary(one, other):
        _, x, y, w, h, kind, _ = N[one]
        _, xx, yy, *_ = N[other]
        dx, dy = xx-x, yy-y
        if kind == "attr":
            t = ((dx/(w/2))**2+(dy/(h/2))**2)**-.5
        elif kind == "rel":
            t = 1/(abs(dx)/(w/2)+abs(dy)/(h/2))
        else:
            t = 1/max(abs(dx)/(w/2),abs(dy)/(h/2))
        return x+t*dx,y+t*dy
    return boundary(a,b), boundary(b,a)

def diagram(c, x0, y0, width):
    c.saveState()
    s = width/W
    c.translate(x0,y0)
    c.scale(s,s)
    c.setLineWidth(1.1)
    c.setStrokeColor(colors.HexColor("#394452"))
    for a,b,label in E:
        (x,y),(xx,yy) = map_points(a,b)
        c.line(x,H-y,xx,H-yy)
        if label:
            c.setFont("Helvetica-Bold",12)
            c.drawCentredString((x+xx)/2+(12 if x==xx else 0),H-(y+yy)/2+(-4 if x==xx else 6),label)
    for name,x,y,w,h,kind,key in N.values():
        y = H-y
        c.setFillColor(colors.HexColor("#e5edf5") if kind=="entity" else colors.white)
        if kind=="entity":
            c.rect(x-w/2,y-h/2,w,h,stroke=1,fill=1)
        elif kind=="attr":
            c.ellipse(x-w/2,y-h/2,x+w/2,y+h/2,stroke=1,fill=1)
        else:
            p=c.beginPath()
            p.moveTo(x-w/2,y)
            p.lineTo(x,y+h/2)
            p.lineTo(x+w/2,y)
            p.lineTo(x,y-h/2)
            p.close()
            c.drawPath(p,stroke=1,fill=1)
        c.setFillColor(colors.HexColor("#171e28"))
        font = "Helvetica-Bold" if kind=="entity" else "Helvetica"
        size = 14 if kind=="entity" else 12
        c.setFont(font,size)
        c.drawCentredString(x,y-4,name)
        if key:
            tw = c.stringWidth(name,font,size)
            c.line(x-tw/2,y-6,x+tw/2,y-6)
    c.restoreState()

def drawio():
    mx = ET.Element("mxfile",host="app.diagrams.net")
    page = ET.SubElement(mx,"diagram",id="healthsync",name="Chen ERD")
    graph = ET.SubElement(page,"mxGraphModel",grid="1",page="1",pageWidth="1000",pageHeight="550")
    root = ET.SubElement(graph,"root")
    ET.SubElement(root,"mxCell",id="0")
    ET.SubElement(root,"mxCell",id="1",parent="0")
    for ident,(title,x,y,w,h,kind,key) in N.items():
        style = {"entity":"rounded=0;fillColor=#e5edf5;fontStyle=1;", "attr":"ellipse;fillColor=#ffffff;", "rel":"rhombus;fillColor=#ffffff;"}[kind]
        v = ET.SubElement(root,"mxCell",id=ident,value=f"<u>{title}</u>" if key else title,
            style=style+"strokeColor=#394452;fontColor=#171e28;html=1;fontSize=13;",vertex="1",parent="1")
        ET.SubElement(v,"mxGeometry",x=str(x-w/2+35),y=str(y-h/2+35),width=str(w),height=str(h),attrib={"as":"geometry"})
    for j,(a,b,label) in enumerate(E):
        dy = "-10" if label else "0"
        edge = ET.SubElement(root,"mxCell",id=f"edge{j}",value=label,
            style="endArrow=none;html=1;strokeColor=#394452;labelBackgroundColor=#ffffff;fontStyle=1;",
            edge="1",parent="1",source=a,target=b)
        ET.SubElement(edge,"mxGeometry",relative="1",y=dy,attrib={"as":"geometry"})
    schema_page(mx)
    ET.indent(mx)
    ET.ElementTree(mx).write(ROOT/"HealthSync_Chen_ERD.drawio",encoding="utf-8",xml_declaration=True)

def schema_page(mx):
    pg = ET.SubElement(mx,"diagram",id="healthsync-schema",name="Relational Schema")
    graph = ET.SubElement(pg,"mxGraphModel",grid="1",page="1",pageWidth="1060",pageHeight="520")
    root = ET.SubElement(graph,"root")
    ET.SubElement(root,"mxCell",id="0")
    ET.SubElement(root,"mxCell",id="1",parent="0")
    def field(ident, label, x, y, w):
        box=ET.SubElement(root,"mxCell",id=ident,value=label,parent="1",vertex="1",
                          style="text;html=1;align=left;verticalAlign=middle;fontSize=14;spacing=0;")
        ET.SubElement(box,"mxGeometry",x=str(x),y=str(y),width=str(w),height="23",attrib={"as":"geometry"})
    tables = [
        ("Patient",70,60,[("patient_id",72,True),("first_name",80,False),("last_name",76,False),("dob",30,False)]),
        ("Doctor",545,60,[("doctor_id",68,True),("doctor_name",97,False),("specialty",67,False)]),
        ("Visit",105,190,[("log_id",55,True),("created_at",81,False),("patient_id",82,False),
                           ("doctor_id",78,False),("has_assessment",125,False)]),
        ("Visit_Symptom",45,325,[("log_id",55,True),("position",67,True),("symptom_id",95,False)]),
        ("Prescription",475,325,[("log_id",55,True),("position",67,True),("medication_id",110,False),
                                  ("dosage",60,False),("refills",45,False)]),
        ("Symptom",125,435,[("symptom_id",85,True),("symptom_name",119,False)]),
        ("Medication",620,435,[("medication_id",104,True),("medication_name",137,False)]),
    ]
    for name,x,y,fields in tables:
        w=len(name)*8+15
        field(name,f"<b>{name}</b>(",x,y,w)
        x+=w
        for i,(label,w,key) in enumerate(fields):
            shown=f"<u>{label}</u>" if key else label
            field(name+"."+label,shown+(", " if i<len(fields)-1 else ")"),x,y,w)
            x+=w
    for j,(a,b,s_y,t_y,s_x,t_x) in enumerate([
        ("Visit.patient_id","Patient.patient_id",0,1,.38,.44),
        ("Visit.doctor_id","Doctor.doctor_id",0,1,.38,.44),
        ("Visit_Symptom.log_id","Visit.log_id",0,1,.34,.28),
        ("Prescription.log_id","Visit.log_id",0,1,.32,.66),
        ("Visit_Symptom.symptom_id","Symptom.symptom_id",1,0,.47,.4),
        ("Prescription.medication_id","Medication.medication_id",1,0,.43,.44),
    ]):
        edge=ET.SubElement(root,"mxCell",id=f"fk{j}",parent="1",edge="1",source=a,target=b,
            style=f"edgeStyle=orthogonalEdgeStyle;endArrow=classic;endFill=1;exitX={s_x};exitY={s_y};entryX={t_x};entryY={t_y};")
        ET.SubElement(edge,"mxGeometry",relative="1",attrib={"as":"geometry"})

if __name__ == "__main__":
    drawio()
    c = canvas.Canvas(str(ROOT/"HealthSync_Chen_ERD.pdf"),pagesize=(W+40,H+40))
    diagram(c,20,20,W)
    c.save()
