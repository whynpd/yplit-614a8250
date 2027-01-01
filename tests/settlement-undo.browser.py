import asyncio, json, base64, time
from pathlib import Path
from playwright.async_api import async_playwright, expect

UID='11111111-1111-4111-8111-111111111111'
FRIEND='33333333-3333-4333-8333-333333333333'
OTHER='44444444-4444-4444-8444-444444444444'
TRIP='22222222-2222-4222-8222-222222222222'
SID='55555555-5555-4555-8555-555555555555'

async def scenario(browser, uid, mode):
 context=await browser.new_context(viewport={'width':1280,'height':1800})
 page=await context.new_page()
 errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.on('console',lambda m: m.type=='error' and print('CONSOLE ERROR:',m.text.split('\n')[0]))
 page.on('response',lambda r: r.status>=400 and r.url.startswith('http://localhost:8080') and errors.append(f'HTTP {r.status}: {r.url}'))
 page.on('requestfailed',lambda r: r.url.startswith('http://localhost:8080') and 'ERR_ABORTED' not in (r.failure or '') and errors.append(f'REQFAIL: {r.url}'))
 user={'id':uid,'email':'test@example.test','aud':'authenticated','role':'authenticated','app_metadata':{},'user_metadata':{}}
 settlement={'id':SID,'trip_id':TRIP,'from_user':UID,'to_user':FRIEND,'amount':50,'currency':'INR','note':None,'settled_at':'2027-01-01T10:00:00Z','created_at':'2027-01-01T10:00:00Z'}
 active=[settlement]
 audit=[{'id':'a1','settlement_id':SID,'trip_id':TRIP,'action':'created','actor_id':UID,'from_user':UID,'to_user':FRIEND,'amount':50,'currency':'INR','created_at':'2027-01-01T10:00:00Z'}]
 deletes=[]
 async def stub(route):
  url=route.request.url
  data=[]
  if '/auth/v1/token' in url:
   encode=lambda obj:base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip('=')
   token=encode({'alg':'HS256'})+'.'+encode({'sub':uid,'exp':int(time.time())+3600,'aud':'authenticated'})+'.test'
   data={'access_token':token,'refresh_token':'test-refresh','token_type':'bearer','expires_in':3600,'user':user}
  elif '/auth/v1/user' in url:data=user
  elif '/rest/v1/user_roles' in url:data=[]
  elif '/rest/v1/profiles' in url:data={'id':uid,'email':user['email'],'display_name':'Test User','avatar_url':None}
  elif '/rest/v1/trip_members' in url:
   data=[{'user_id':i,'role':'member','profile':{'id':i,'display_name':n,'avatar_url':None}} for i,n in [(UID,'Payer'),(FRIEND,'Receiver'),(OTHER,'Observer')]]
   if 'trip:trips' in url: data=[]
  elif '/rest/v1/trips' in url:data={'id':TRIP,'name':'Test Trip','base_currency':'INR','created_by':UID,'cover_url':None,'destination':None,'start_date':None,'invite_code':'TEST'}
  elif '/rest/v1/expenses' in url:data=[{'id':'expense','payer_id':FRIEND,'amount':100}]
  elif '/rest/v1/expense_splits' in url:data=[{'expense_id':'expense','user_id':UID,'amount':50},{'expense_id':'expense','user_id':FRIEND,'amount':50}]
  elif '/rest/v1/settlement_audit' in url:data=list(audit)
  elif '/rest/v1/settlements' in url:
   if route.request.method=='DELETE':
    assert f'id=eq.{SID}' in url and f'trip_id=eq.{TRIP}' in url
    deletes.append(SID)
    if mode=='empty': data=[]
    elif mode=='error':
     await route.fulfill(status=403,content_type='application/json',body=json.dumps({'message':'Permission denied'}));return
    else:
     active.clear()
     audit.insert(0,{**audit[0],'id':'a2','action':'deleted','actor_id':uid,'created_at':'2027-01-01T12:00:00Z'})
     data=[{'id':SID}]
   else:data=list(active)
  await route.fulfill(status=200,content_type='application/json',body=json.dumps(data))
 await page.route('**/auth/v1/**',stub)
 await page.route('**/rest/v1/**',stub)
 try:
  await page.goto('http://localhost:8080/auth',wait_until='domcontentloaded')
  await expect(page.get_by_role('button',name='Continue with Google',exact=True)).to_be_visible()
  await page.get_by_label('Email',exact=True).fill(user['email'])
  await page.get_by_label('Password',exact=True).fill('browser-test-only')
  await page.get_by_role('button',name='Sign in',exact=True).click()
  await expect(page.get_by_role('heading',name='My Trips',exact=True)).to_be_visible()
  await page.goto(f'http://localhost:8080/trips/{TRIP}/balances',wait_until='domcontentloaded')
  await expect(page.get_by_role('heading',name='Recorded settlements',exact=True)).to_be_visible()
  await expect(page.get_by_text('All settled. 🌴',exact=True)).to_be_visible()
  if uid==OTHER:
   await expect(page.get_by_role('button',name='Undo',exact=True)).to_have_count(0)
   assert not deletes
   print('PASS: unrelated member cannot undo')
  else:
   await page.get_by_role('button',name='Undo',exact=True).click()
   dialog=page.get_by_role('alertdialog')
   await expect(dialog).to_be_visible()
   await expect(dialog).to_contain_text('It does not reverse an actual bank transfer.')
   await dialog.get_by_role('button',name='Cancel',exact=True).click()
   await expect(dialog).to_have_count(0)
   assert not deletes
   print('PASS: cancel preserves settlement')
   await page.get_by_role('button',name='Undo',exact=True).click()
   await dialog.get_by_role('button',name='Undo settlement',exact=True).click()
   if mode in ('empty','error'):
    await expect(page.get_by_text('Could not undo settlement. Refresh and try again.',exact=True)).to_be_visible()
    await expect(dialog).to_be_visible()
    assert len(active)==1
    await dialog.get_by_role('button',name='Cancel',exact=True).click()
    await expect(page.get_by_text('All settled. 🌴',exact=True)).to_be_visible()
    print(f'PASS: {mode} response preserves settlement and shows failure')
   else:
    await expect(dialog).to_have_count(0)
    await expect(page.get_by_text('No recorded settlements.',exact=True)).to_be_visible()
    await expect(page.get_by_text('undone',exact=True)).to_be_visible()
    await expect(page.get_by_role('button',name='Settle',exact=True)).to_be_visible()
    balances=page.locator('section').filter(has=page.get_by_role('heading',name='Balances',exact=True))
    await expect(balances).to_contain_text('-₹50.00')
    await expect(balances).to_contain_text('+₹50.00')
    assert deletes==[SID]
    print(f'PASS: {uid} undo restores debt and audit history')
    await page.set_viewport_size({'width':390,'height':844})
    await expect(page.get_by_text('No recorded settlements.',exact=True)).to_be_visible()
    await page.screenshot(path=str(Path(__file__).parent/'undo-mobile.png'))
  if errors:raise AssertionError(errors)
 except Exception:
  print('FAILED at',page.url)
  print(await page.locator('body').aria_snapshot())
  await page.screenshot(path=str(Path(__file__).parent/'failure.png'))
  raise
 finally:await context.close()

async def main():
 async with async_playwright() as p:
  browser=await p.chromium.launch(headless=True)
  for uid,mode in [(UID,'success'),(FRIEND,'success'),(OTHER,'success'),(UID,'empty'),(UID,'error')]:
   await scenario(browser,uid,mode)
  await browser.close()
asyncio.run(main())
