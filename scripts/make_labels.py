"""Write eval/labels.csv: answers typed from the photos themselves, never from folder or file names."""
import csv,hashlib,json,sys
from pathlib import Path
top=json.load(open(sys.argv[1])); base=Path(sys.argv[1]).parent
P="Pantoprazole 40 mg (Gastro-resistant) and Domperidone 30 mg (Prolonged-release) Capsules"
T={0:P,1:"Isosorbide Mononitrate 20 mg Tablets",2:"Fluoxetine 20 mg Capsules",3:"Pantoprazole 40 mg (Gastro-resistant) Tablets",
4:"Paracetamol 500 mg Tablets",5:"Misoprostol 200 mcg Tablets",7:"Cyclosporine 50 mg Capsules",8:"Pantoprazole 40 mg (Gastro-resistant) Tablets",
9:"Alendronate Sodium 70 mg Tablets",11:"Ondansetron 4 mg Orally Disintegrating Tablets",12:"Metformin Hydrochloride 500 mg Tablets",
17:"Omeprazole 20 mg (Gastro-resistant) Capsules",19:"Levothyroxine Sodium 125 mcg Tablets",21:"Dabigatran Etexilate 110 mg Capsules",
22:"Potassium Chloride 600 mg Tablets",23:"Ezetimibe 10 mg Tablets",24:"Carvedilol 6.25 mg Tablets",25:"Febuxostat 80 mg Tablets",
26:"Metoprolol Succinate 50 mg (Prolonged-release) Tablets",27:"Ramipril 5 mg Tablets",29:"Diltiazem Hydrochloride 60 mg (Conventional release) Tablets",
30:"Enalapril Maleate 2.5 mg Tablets",31:"Omeprazole 20 mg (Gastro-resistant) Capsules",32:"Fexofenadine Hydrochloride 180 mg Tablets",
33:"Atenolol 50 mg Tablets",35:P,38:"Warfarin Sodium 2 mg Tablets",39:"Paracetamol 650 mg Tablets",43:"Metronidazole 400 mg Tablets",
47:"Enalapril Maleate 5 mg Tablets",49:"Citalopram Hydrobromide 20 mg Tablets",51:"Carvedilol 12.5 mg Tablets",52:"Atenolol 50 mg Tablets",
55:"Ticagrelor 90 mg Tablets",56:"Warfarin Sodium 1 mg Tablets",57:"Venlafaxine 150 mg (Extended release) Tablets",
58:"Terbinafine Hydrochloride 250 mg Tablets",59:"Spironolactone 25 mg Tablets"}
N={6:"tablet side only, no text",45:"capsule side only, no text",46:"tablet side only, no text",48:"tablet side only, no text",
10:"strength only inside the brand name",20:"strength only inside the brand name",34:"linagliptin strength not visible",
42:"strength only inside the brand name",50:"strength shown without a unit",53:"strength only inside the brand name",54:"front says 300 mg, side says 100 mg"}
DEV={3,12,17,23,27,33,35,43,45,52,53}
with open('eval/labels.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['id','split','file','sha256','truth','note'])
    for i in sorted({**T,**N}):
        p=base/top[i]
        w.writerow([f's{i:02d}','dev' if i in DEV else 'test',str(Path(top[i]).relative_to('strips/x')),hashlib.sha256(p.read_bytes()).hexdigest(),T.get(i,''),N.get(i,'')])
print(len(T),'readable',len(N),'must be refused')
