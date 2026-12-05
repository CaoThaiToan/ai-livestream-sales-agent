"""Reproduce simulated, human-review-pending engineering inputs; never a handoff pack."""
import csv
import hashlib
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[3]
DEST = Path(__file__).parent / 'technical_fixture'

def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))

def write_csv(name, headers, rows):
    with (DEST / (name + '.csv')).open('w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=headers.split(','), lineterminator='\n')
        writer.writeheader(); writer.writerows(rows)

def main():
    DEST.mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'data/products.json', DEST/'products.json')
    rules = [
        ('FREE', 'Technical free standard shipping', 'free_shipping', [('delivery_type','eq','standard'), ('order_total_vnd','gte',300000)], {'shipping_fee_vnd':0}),
        ('STANDARD-INNER', 'Technical inner standard shipping', 'standard_shipping_inner', [('delivery_type','eq','standard'),('order_total_vnd','lt',300000),('destination_zone','eq','inner_hn_hcm')], {'shipping_fee_vnd':20000}),
        ('STANDARD-OTHER', 'Technical other standard shipping', 'standard_shipping_other', [('delivery_type','eq','standard'),('order_total_vnd','lt',300000),('destination_zone','eq','outer_or_other')], {'shipping_fee_vnd':30000}),
        ('EXPRESS', 'Technical inner express shipping', 'express_shipping_inner', [('delivery_type','eq','express'),('destination_zone','eq','inner_hn_hcm')], {'shipping_fee_vnd':40000}),
        ('RETURN', 'Technical manufacturer return', 'manufacturer_return', [('days_since_receipt','gte',0),('days_since_receipt','lte',7),('manufacturer_fault','eq',True),('box_present','eq',True),('accessories_complete','eq',True),('manual_present','eq',True),('gift_state','in',['not_supplied','all_supplied_present']),('has_excluded_damage','eq',False)], {'exchange_ratio':'1_to_1'}),
    ]
    policies = []
    for ident, label, kind, conditions, outcome in rules:
        policies.append({'id':'TEST-POLICY-'+ident, 'label':label, 'rule':{'kind':kind, 'scope':{'kind':'store'},'when':{'all':[{'field':f,'op':o,'value':v} for f,o,v in conditions]},'then':outcome}})
    (DEST/'policies.json').write_text(json.dumps(policies, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    (DEST/'pack.json').write_text(canonical({'schema_version':'week9-kg-v1','pack_kind':'technical_fixture','pack_id':'simulated-catalog-structured-policy-regression'})+'\n', encoding='utf-8')
    sources=[]
    for sid, path in [('catalog','products.json'),('policy','policies.json')]:
        raw=(DEST/path).read_bytes(); digest=hashlib.sha256(raw).hexdigest()
        sources.append(dict(source_id=sid,path=path,snapshot='sha256:'+digest,raw_sha256=digest,lf_sha256=hashlib.sha256(raw.decode().replace('\r\n','\n').replace('\r','\n').encode()).hexdigest(),data_type='simulated',review_status='pending',reviewed_by='',reviewed_at=''))
    write_csv('knowledge_sources','source_id,path,snapshot,raw_sha256,lf_sha256,data_type,review_status,reviewed_by,reviewed_at',sources)
    entities=[]; facts=[]; aliases=[]; shared={}
    def selector(pid, field, index=None):
        result=dict(kind='product_field',product_id=pid,field=field)
        if index is not None: result['index']=index
        return canonical(result)
    def entity(eid, typ, label, source, sel):
        entities.append(dict(entity_id=eid,entity_type=typ,label=label,source_id=source,source_selector=sel))
    def fact(subject,pred,sel,value=None,obj='',typ='',unit='',source='catalog'):
        facts.append(dict(fact_id=f'{subject}:{pred}:{len(facts):04d}',subject_id=subject,predicate=pred,object_id=obj,literal_value=canonical(value) if not obj else '',value_type=typ if not obj else 'entity',unit=unit,source_id=source,source_selector=sel))
    for product in json.loads((DEST/'products.json').read_text()):
        pid=product['id']; entity(pid,'Product',product['name'],'catalog',selector(pid,'name'))
        for field,typ,unit in [('name','string',''),('description','string',''),('price_vnd','integer','VND'),('stock','integer','piece'),('warranty_months','integer','month')]:
            fact(pid,field,selector(pid,field),product[field],typ=typ,unit=unit)
        for field,pred,typ in [('category','IN_CATEGORY','Category'),('features','HAS_FEATURE','Feature'),('suitable_for','SUITABLE_FOR','UseCase')]:
            values=product[field] if isinstance(product[field],list) else [product[field]]
            for i,label in enumerate(values):
                sel=selector(pid,field,i if isinstance(product[field],list) else None)
                key=(typ,label)
                if key not in shared:
                    shared[key]=typ.lower()+':'+hashlib.sha256(label.encode()).hexdigest()[:16]
                    entity(shared[key],typ,label,'catalog',sel)
                fact(pid,pred,sel,obj=shared[key])
        aliases.append(dict(alias=product['name'],entity_id=pid,source_id='catalog',source_selector=selector(pid,'name'),notes='Exact simulated source name'))
    aliases.append(dict(alias='M220',entity_id='SP001',source_id='catalog',source_selector=selector('SP001','name'),notes='Source name token, technical fixture'))
    for p in policies:
        sel=lambda field:canonical(dict(kind='policy_record',policy_id=p['id'],field=field))
        entity(p['id'],'PolicyClause',p['label'],'policy',sel('label'))
        fact(p['id'],'policy_rule',sel('rule'),p['rule'],typ='json',source='policy')
    write_csv('entities','entity_id,entity_type,label,source_id,source_selector',entities)
    write_csv('facts','fact_id,subject_id,predicate,object_id,literal_value,value_type,unit,source_id,source_selector',facts)
    write_csv('aliases','alias,entity_id,source_id,source_selector,notes',aliases)

if __name__=='__main__': main()
