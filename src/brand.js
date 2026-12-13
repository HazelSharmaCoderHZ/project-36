export const brand = {
  name: 'Vibly',
  tagline: 'Share better. Connect smarter.',
  colors: { accent: '#635BDB', background: '#FFFFFF', text: '#171717', secondary: '#F5F5F7' },
}

// Fictional preview-only identities and posts. This data is never written to the backend.
export const demoAccounts = [
  { name: 'Aryan Chaudhary', username: 'aryanch', bio: 'Finding small details in big cities.', avatar: '/images/aryan.svg' },
  { name: 'Nishtha Sharma', username: 'nishthasharma', bio: 'Slow mornings, long walks, good light.', avatar: '/images/nishtha.svg' },
  { name: 'Yash Mathur', username: 'yashmathur', bio: 'Weekend trails and everyday frames.', avatar: '/images/yash.svg' },
  { name: 'Alok Pal', username: 'alokpal', bio: 'Collecting corners, colours, and coffee.', avatar: '/images/alok.svg' },
  { name: 'Shreya Saravanan', username: 'shreyasaravanan', bio: 'Sketchbook in my bag, always.', avatar: '/images/shreya.svg' },
  { name: 'Avni Bansal', username: 'avnibansal', bio: 'Plants, pottery, and other little joys.', avatar: '/images/avni.svg' },
  { name: 'Palak Jain', username: 'palakjain', bio: 'A curious cook learning as I go.', avatar: '/images/palak.svg' },
  { name: 'Neha Satish', username: 'nehasatish', bio: 'Notes from nearby and far away.', avatar: '/images/neha.svg' },
]

export const currentUser = demoAccounts[1]
export const demoPosts = [
  { id: 'post-aryan', handle: 'aryanch', name: 'Aryan Chaudhary', avatar: '/images/aryan.svg', image: '/images/plant-room.svg', alt: 'Sunlit room with leafy plants', location: 'Pune', caption: 'Found a quiet corner and stayed for another cup.', likes: 128, comments: 14, time: '2 hours ago', owned: false },
  { id: 'post-nishtha', handle: 'nishthasharma', name: 'Nishtha Sharma', avatar: currentUser.avatar, image: '/images/coast.svg', alt: 'Quiet coastline at dusk with a sailboat', location: 'Alibaug', caption: 'Took the long way home. Would recommend.', likes: 86, comments: 9, time: '5 hours ago', owned: true },
  { id: 'post-yash', handle: 'yashmathur', name: 'Yash Mathur', avatar: '/images/yash.svg', image: '/images/morning.svg', alt: 'Coffee and a book in warm morning light', location: 'Jaipur', caption: 'A slow start, and nowhere else to be.', likes: 214, comments: 22, time: 'Yesterday', owned: false },
]
export const suggestedUsers = demoAccounts.filter(user => user.username !== currentUser.username && !demoPosts.some(post => post.handle === user.username)).map((user, index) => ({
  handle: user.username, name: user.name, avatar: user.avatar,
  note: ['Suggested for you', 'A familiar face', 'Suggested for you', 'New to Vibly', 'Suggested for you'][index],
}))
