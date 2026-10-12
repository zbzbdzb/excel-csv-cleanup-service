"""Self-authored fictional demo. Python 3.11+, standard library only.
This implements the published four-column demonstration, not arbitrary workbooks.
"""
from pathlib import Path
from decimal import Decimal, InvalidOperation
from datetime import datetime
import argparse, csv, json, re

FIELDS=['order_id','order_date','shop','amount']

def date_value(raw):
    for fmt in ['%Y-%m-%d','%Y/%m/%d','%Y.%m.%d','%Y年%m月%d日']:
        try:return datetime.strptime(raw,fmt).date().isoformat()
        except ValueError:pass
    raise ValueError('日期无效或格式未约定')

def amount_value(raw):
    text=raw.strip()
    if text.startswith(('￥','¥')):text=text[1:].strip()
    if not re.fullmatch(r'-?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d{1,2})?',text):
        raise ValueError('金额无效；仅接受人民币数值、最多两位小数')
    try:amount=Decimal(text.replace(',',''))
    except InvalidOperation:raise ValueError('金额无效')
    return f'{amount:.2f}'

def process(paths):
    raw_rows=[];valid=[];exceptions=[]
    for path in sorted(paths,key=lambda p:p.name):
        with path.open(encoding='utf-8-sig',newline='') as f:
            reader=csv.DictReader(f)
            if reader.fieldnames!=FIELDS:raise ValueError(f'{path.name}:列必须为{FIELDS}')
            for rowno,row in enumerate(reader,2):
                raw={**row,'source':path.name,'source_row':rowno};raw_rows.append(raw)
                try:
                    if None in row or any(row[k] is None for k in FIELDS):raise ValueError('列数不匹配')
                    order_id=row['order_id'].strip();shop=row['shop'].strip()
                    if not order_id:raise ValueError('订单号为空')
                    if not shop:raise ValueError('店铺为空')
                    if order_id.startswith(('=','+','-','@')) or shop.startswith(('=','+','-','@')):
                        raise ValueError('文本可能被表格程序当成公式，保留原文待确认')
                    valid.append({'order_id':order_id,'order_date':date_value(row['order_date'].strip()),'shop':shop,'amount':amount_value(row['amount']), 'source':path.name,'source_row':rowno})
                except ValueError as e:exceptions.append({**raw,'reason':str(e)})
    groups={}
    for row in valid:groups.setdefault(row['order_id'],[]).append(row)
    cleaned=[];duplicates=[]
    for order_id,rows in sorted(groups.items()):
        variants={tuple(r[k] for k in FIELDS) for r in rows}
        if len(variants)>1:
            exceptions.extend({**r,'reason':'同一订单号存在冲突；全部保留待确认，未计入汇总'} for r in rows)
        else:
            cleaned.append(rows[0]);duplicates.extend({**r,'reason':'标准化后完全重复；保留第一条'} for r in rows[1:])
    shops={}
    for row in cleaned:
        shop=shops.setdefault(row['shop'],{'rows':0,'amount':Decimal('0')});shop['rows']+=1;shop['amount']+=Decimal(row['amount'])
    summary=[{'shop':shop,'orders':v['rows'],'amount':f"{v['amount']:.2f}"} for shop,v in sorted(shops.items())]
    return {'fictional_demo':True,'rules_version':'2026-10-12-v1','raw':raw_rows,'cleaned':cleaned,'exceptions':exceptions,'duplicates':duplicates,'summary':summary,'totals':{'input_rows':len(raw_rows),'accepted_rows':len(cleaned),'exception_rows':len(exceptions),'duplicate_rows':len(duplicates),'amount':f"{sum((Decimal(r['amount']) for r in cleaned),Decimal('0')):.2f}"}}

def write_outputs(result,out):
    out.mkdir(parents=True,exist_ok=True)
    columns={'cleaned':FIELDS+['source','source_row'],'exceptions':['source','source_row']+FIELDS+['reason'],'duplicates':['source','source_row']+FIELDS+['reason'],'summary':['shop','orders','amount']}
    for key,fields in columns.items():
        with (out/(key+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader()
            for row in result[key]:
                safe={}
                for k in fields:
                    value=row.get(k,'');validated_number=k in ['orders','source_row'] or (k=='amount' and key in ['cleaned','summary','duplicates'])
                    safe[k]="'"+str(value) if not validated_number and str(value).startswith(('=','+','-','@')) else value
                writer.writerow(safe)
    (out/'demo-result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--input-dir',type=Path,required=True);parser.add_argument('--output-dir',type=Path,required=True);args=parser.parse_args()
    if args.input_dir.resolve()==args.output_dir.resolve():parser.error('输入与输出目录须不同')
    paths=list(args.input_dir.glob('*.csv'))
    if not paths:parser.error('未找到CSV输入')
    result=process(paths);write_outputs(result,args.output_dir);print(json.dumps(result['totals'],ensure_ascii=False))
