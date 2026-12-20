import asyncio, json, base64, time
from pathlib import Path
from playwright.async_api import async_playwright, expect

async def main():
 async with async_playwright() as p:
  browser = await p.chromium.launch(headless=True)
  context = await browser.new_context(viewport={"width":1280,"height":1800})
  page = await context.new_page()
  page.on('pageerror', lambda e: print('PAGEERROR', e))
  uid='11111111-1111-4111-8111-111111111111'
  trip='22222222-2222-4222-8222-222222222222'
  friend='33333333-3333-4333-8333-333333333333'
  user={'id':uid,'email':'admin@example.test','aud':'authenticated','role':'authenticated','app_metadata':{},'user_metadata':{}}
  people=[{'user_id':uid,'email':'admin@example.test','display_name':'Test Admin','member_id':'owner','member_role':'owner','whitelisted':True},{'user_id':friend,'email':'friend@example.test','display_name':'Test Friend','member_id':None,'member_role':None,'whitelisted':True},{'user_id':None,'email':'pending@example.test','display_name':None,'member_id':None,'member_role':None,'whitelisted':True}]
  mutations=[]
  async def stub(route):
   url=route.request.url
   data=[]
   if '/auth/v1/token' in url:
    encode=lambda obj:base64.urlsafe_b64encode(json.dumps(obj).encode()).decode().rstrip('=')
    token=encode({'alg':'HS256'})+'.'+encode({'sub':uid,'exp':int(time.time())+3600,'aud':'authenticated'})+'.test'
    data={'access_token':token,'refresh_token':'test-refresh','token_type':'bearer','expires_in':3600,'user':user}
   elif '/auth/v1/user' in url: data=user
   elif '/rest/v1/user_roles' in url: data=[{'role':'admin'}]
   elif '/rest/v1/profiles' in url: data={'id':uid,'email':user['email'],'display_name':'Test Admin','avatar_url':None}
   elif '/rest/v1/rpc/admin_list_trips' in url: data=[{'id':trip,'name':'Test Mountain Trip','created_by':uid}]
   elif '/rest/v1/rpc/admin_trip_people' in url: data=people
   elif '/rest/v1/rpc/admin_change_trip_member' in url:
    body=route.request.post_data_json
    assert body['_trip_id']==trip and body['_user_id']==friend
    mutations.append(body['_action'])
    people[1]['member_id']='friend-member' if body['_action']=='add' else None
    data=None
   await route.fulfill(status=200,content_type='application/json',body=json.dumps(data))
  await page.route('**/auth/v1/**',stub)
  await page.route('**/rest/v1/**',stub)
  try:
   await page.goto('http://localhost:8080/auth',wait_until='domcontentloaded')
   await expect(page.get_by_role('button',name='Continue with Google',exact=True)).to_be_visible()
   await page.get_by_label('Email',exact=True).fill('admin@example.test')
   await page.get_by_label('Password',exact=True).fill('browser-test-only')
   await page.get_by_role('button',name='Sign in',exact=True).click()
   await expect(page.get_by_role('heading',name='My Trips',exact=True)).to_be_visible()
   await page.goto('http://localhost:8080/admin',wait_until='domcontentloaded')
   await expect(page.get_by_role('combobox',name='Choose trip',exact=True)).to_be_visible()
   await page.get_by_role('combobox',name='Choose trip',exact=True).click()
   await page.get_by_role('option',name='Test Mountain Trip',exact=True).click()
   await expect(page.get_by_text('Trip creator',exact=True)).to_be_visible()
   await expect(page.get_by_role('button',name='Remove admin@example.test from trip',exact=True)).to_have_count(0)
   await expect(page.get_by_role('button',name='Add pending@example.test to trip',exact=True)).to_be_disabled()
   print('PASS: creator protected and unregistered allow-list entry disabled')
   await page.get_by_role('button',name='Add friend@example.test to trip',exact=True).click()
   await expect(page.get_by_role('heading',name='Current members (2)',exact=True)).to_be_visible()
   await expect(page.get_by_role('button',name='Add friend@example.test to trip',exact=True)).to_have_count(0)
   print('PASS: registered allow-list person added, duplicate add control removed')
   await page.get_by_role('button',name='Remove friend@example.test from trip',exact=True).click()
   await expect(page.get_by_role('alertdialog')).to_be_visible()
   await page.get_by_role('button',name='Cancel',exact=True).click()
   assert mutations==['add']
   await page.get_by_role('button',name='Remove friend@example.test from trip',exact=True).click()
   await page.get_by_role('button',name='Remove member',exact=True).click()
   await expect(page.get_by_role('heading',name='Current members (1)',exact=True)).to_be_visible()
   await expect(page.get_by_role('button',name='Add friend@example.test to trip',exact=True)).to_be_enabled()
   assert mutations==['add','remove']
   print('PASS: removal requires confirmation and preserves allow-list entry')
   await page.screenshot(path=str(Path('/tmp/browser/admin-membership/admin.png')))
  except Exception:
   print(await page.locator('body').aria_snapshot())
   raise
  await browser.close()
asyncio.run(main())
