import re,html,csv,random,collections,sys
p=open(sys.argv[1]).read()
rows=[]
for tr in re.split(r'<tr\b',p)[1:]:
    c=[re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',x.split('>',1)[1]))).strip() for x in re.split(r'<t[dh]\b',tr)[1:]]
    if len(c)>=5 and c[0].isdigit(): rows.append(c)
print(len(rows),set(map(len,rows)),rows[:2])
with open('data/janaushadhi_2026-12-27.csv','w',newline='') as f:
    w=csv.writer(f); w.writerow(['drug_code','generic_name','unit_size','mrp'])
    for r in rows: w.writerow(r[1:5])
n=[r[2] for r in rows]; random.seed(3)
if n:
    print('\n'.join(random.sample(n,45)))
    print(collections.Counter(r[3] for r in rows).most_common(20))
    print([x for x in n if re.search(r'\b(SR|ER|XR|XL|CR|MR|PR|OD|DSR)\b',x)][:14])
    print([(r[2],r[3],r[4]) for r in rows if re.search('pantoprazole|warfarin|venlafaxine|diltiazem|metoprolol',r[2],re.I)])
