"""Shared A4 geometry in millimetres. ID marks encode page, orientation and form version."""
PAGES=[
'时分年今后前到从出进还道遇远近回因园同问间开关所作住位休信候但使你件任行很得往待长实安定完学它容经给结级线统认让请语读记谢谁打提把接指持找拉报推样林相机校村本格新路跑足跟起现理班玩点然照知做放故数部最',
'清情晴睛精静青深法湖流洗活油温游酒沙港湾快慢怕性忙悦懂感愿念忘恋怎步建边速选运连送通题重直真其文微越超春夏秋雪雷幅面常满节茶药落芳英笔答笑第算管展层原度应变望命民生界事物代成美量器留喜餐藏舞赢难戴别斯']
assert len(set(''.join(PAGES)))==200 and list(map(len,PAGES))==[100,100]
CORNERS=[(12,12),(198,12),(198,285),(12,285)]
CODES=['11001010','10110100']
def center(i):return 24+(i%10)*18,46+(i//10)*24.65
def mark(i):return 22+i*4,285
