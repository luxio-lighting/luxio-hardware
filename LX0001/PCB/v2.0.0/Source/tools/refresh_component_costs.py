import json,csv,pathlib,datetime,urllib.request,concurrent.futures,collections,hashlib,time
root=pathlib.Path(__file__).resolve().parents[2]
src=root/'Source'; assets=root/'Assets/components'; assets.mkdir(parents=True,exist_ok=True)
boards=100
parts=sum((json.load(open(src/f)) for f in ['core_parts.json','io_parts.json','power_parts.json']),[])
removed={'U10','C110','R105','R110','R102','J4'}
assert not any(p['ref'] in removed for p in parts), 'Parts manifest still contains removed references'
assert {p['ref']:p.get('lcsc') for p in parts if p['ref'] in ('U1','J2','J3')}=={'U1':'C3013940','J2':'C395878','J3':'C395880'}
source_hashes={f:hashlib.sha256((src/f).read_bytes()).hexdigest() for f in ['core_parts.json','io_parts.json','power_parts.json']}
groups=collections.defaultdict(list); excluded=[]; partmanifest=[]
for p in parts:
 p=dict(p)
 if p['ref'] in removed or p.get('dnp') or not p.get('lcsc'):
  excluded.append({'ref':p['ref'],'value':p.get('value'),'reason':'removed' if p['ref'] in removed else 'DNP' if p.get('dnp') else 'PCB feature, no purchased part'})
  continue
 groups[p['lcsc']].append(p)
 partmanifest.append({'ref':p['ref'],'lcsc':p['lcsc'],'value':p['value'],'side':p.get('side','Top')})

api='https://jlcpcb.com/api/overseas-pcb-order/v1/smtComponentShopCart/getComponentDetail?componentCode='
def fetch(code):
 u=api+code
 try:
  d=json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=30))['data']
  if not d: raise ValueError('empty component data')
  now=datetime.datetime.now(datetime.timezone.utc).isoformat()
  keep=['componentCode','componentBrandEn','componentModelEn','componentSpecificationEn','stockCount','overseasStockCount','prices','buyPrices','jlcPrices','leastNumber','lossNumber','largeUsageLossRatio','minPurchaseNum','leastPatchNumber','componentLibraryType','assemblyProcess','assemblyMode','assemblyModeBatch','specialComponentFee','orderInstructionEnglish','componentStatus','dataManualUrl']
  snap={k:d.get(k) for k in keep};snap.update(source_url=u,retrieved_utc=now)
  for field in ['prices','buyPrices','jlcPrices']:
   if snap.get(field):snap[field]=[{k:v for k,v in x.items() if k in ['startNumber','endNumber','productPrice']} for x in snap[field]]
  return code,snap,None
 except Exception as e:return code,None,str(e)

results={};errors={}
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
 for code,d,error in pool.map(fetch,sorted(groups)):
  if error:errors[code]=error
  else:results[code]=d
if errors:
 time.sleep(1)
 for code in list(errors):
  _,d,error=fetch(code)
  if not error:results[code]=d;del errors[code]

rows=[];total=0;shortages=[];unknown=[]
for code,ps in sorted(groups.items()):
 qty=len(ps)*boards;d=results.get(code,{})
 tiers=d.get('prices') or [];valid=[p for p in tiers if p['startNumber']<=qty and (p['endNumber']<0 or qty<=p['endNumber'])]
 price=valid[0]['productPrice'] if valid else None;stock=d.get('stockCount');short=max(0,qty-stock) if isinstance(stock,(int,float)) else None
 if price is not None:total+=price*qty
 else:unknown.append(code)
 if short:shortages.append({'lcsc':code,'refs':[p['ref'] for p in ps],'mpn':d.get('componentModelEn'),'required':qty,'stock':stock,'shortfall':short})
 row={'LCSC':code,'References':','.join(p['ref'] for p in ps),'Configured values':' / '.join(sorted(set(p['value'] for p in ps))),'Manufacturer':d.get('componentBrandEn',''),'Manufacturer part':d.get('componentModelEn',''),'Quantity per board':len(ps),'Board quantity':boards,'Required quantity':qty,'Unit price USD':price,'Extended price USD':round(price*qty,6) if price is not None else None,'Cost per board USD':round(price*len(ps),6) if price is not None else None,'Stock':stock,'Stock shortfall':short,'Assembly process':d.get('assemblyProcess',''),'Assembly mode':d.get('assemblyMode',''),'Library type':d.get('componentLibraryType',''),'Retrieved UTC':d.get('retrieved_utc',''),'Source URL':d.get('source_url',api+code),'Notes':errors.get(code,'')}
 rows.append(row)
assert sum(len(ps) for ps in groups.values())==77
assert source_hashes=={f:hashlib.sha256((src/f).read_bytes()).hexdigest() for f in source_hashes}, 'Parts files changed during the fetch; run again'
with (src/'component-costs.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
now=datetime.datetime.now(datetime.timezone.utc).isoformat()
snapshot={'retrieved_utc':now,'source':'JLCPCB public component detail API','components':results,'fetch_errors':errors}
(assets/'jlcpcb-component-cost-snapshot.json').write_text(json.dumps(snapshot,indent=2)+'\n')
summary={
 'model':'LX0001','revision':'v2.0.0','retrieved_utc':now,'currency':'USD','board_quantity':boards,
 'price_basis':'JLCPCB public prices tier covering fitted quantity per board ×100; no inventory account discounts or bundled assembler pricing.',
 'fitted_parts_per_board':sum(len(ps) for ps in groups.values()),'unique_fitted_component_codes':len(groups),
 'component_total_usd_for_100_boards':round(total,4),'component_cost_per_board_usd':round(total/boards,6),
 'complete_prices':not unknown,'unknown_prices':unknown,'fetch_errors':errors,
 'stock_shortages':shortages,'all_required_parts_in_stock':not shortages and not errors,
 'excluded_costs':['bare PCB fabrication','SMT assembly','extended-part loading/setup fees','THT insertion and manual/wave soldering','stencil/tooling/fixtures','assembly wastage and spare components','MOQ/pack quantity uplift','shipping','taxes','testing/programming'],
 'tht_connectors':{'parts':[{'ref':'J2','lcsc':'C395878','quantity_per_board':1},{'ref':'J3','lcsc':'C395880','quantity_per_board':1}],'quantity_per_board':2,'jlc_api_process':'THT','jlc_api_mode':'manualWeld','fee':'Excluded; no fee estimate. Use final JLCPCB Standard PCBA quotation.'},
 'overrides':{},'removed_refs':sorted(removed),
 'excluded_references':excluded,'fitted_manifest':sorted(partmanifest,key=lambda p:p['ref']),
 'source_urls':[api+code for code in sorted(groups)],
 'source_parts_hashes_sha256':source_hashes,
 'snapshot_asset':'../Assets/components/jlcpcb-component-cost-snapshot.json',
 'largest_component_costs_per_board':sorted([{'lcsc':r['LCSC'],'mpn':r['Manufacturer part'],'refs':r['References'],'cost_per_board_usd':r['Cost per board USD']} for r in rows if r['Cost per board USD'] is not None],key=lambda r:r['cost_per_board_usd'],reverse=True)[:12]
}
(src/'component-costs-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps({k:summary[k] for k in ['retrieved_utc','fitted_parts_per_board','unique_fitted_component_codes','component_cost_per_board_usd','component_total_usd_for_100_boards','complete_prices','unknown_prices','stock_shortages','fetch_errors','largest_component_costs_per_board']},indent=2))
