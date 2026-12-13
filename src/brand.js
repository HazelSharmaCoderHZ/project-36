export const brand = { name: 'Vibly', tagline: 'Share better. Connect smarter.', colors: { accent: '#635BDB', background: '#FFFFFF', text: '#171717', secondary: '#F5F5F7' } }
export const currentUser = { name: 'Mira Chen', handle: 'miramakes', avatar: '/images/mira.svg' }
export const demoPosts = [
 { id:'p1', handle:'studiofern', name:'Fern & Form', avatar:'/images/fern.svg', image:'/images/plant-room.svg', alt:'Sunlit room with leafy plants', location:'Portland, Oregon', caption:'A little afternoon light goes a long way. The corner we never want to leave. 🌿', likes:128, comments:14, time:'2 hours ago', owned:false },
 { id:'p2', handle:'miramakes', name:'Mira Chen', avatar:currentUser.avatar, image:'/images/coast.svg', alt:'Quiet coastline at dusk with a sailboat', location:'North Shore', caption:'Took the long way home. Would recommend.', likes:86, comments:9, time:'5 hours ago', owned:true },
 { id:'p3', handle:'slowmornings', name:'Slow Mornings', avatar:'/images/mornings.svg', image:'/images/morning.svg', alt:'Coffee and a book in warm morning light', location:'Copenhagen', caption:'No plans until the second cup.', likes:214, comments:22, time:'Yesterday', owned:false },
]
export const suggestedUsers = [ {handle:'ari.draws',name:'Ari Flores',avatar:'/images/ari.svg',note:'Suggested for you'}, {handle:'fieldnotes',name:'Field Notes Club',avatar:'/images/field.svg',note:'Followed by studiofern'}, {handle:'noah.outside',name:'Noah Bennett',avatar:'/images/noah.svg',note:'New to Vibly'} ]
