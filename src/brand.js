import demoContent from '../data/demo_accounts.json'

export const brand = {
  name: 'Vibly',
  tagline: 'Share better. Connect smarter.',
  colors: { accent: '#635BDB', background: '#FFFFFF', text: '#171717', secondary: '#F5F5F7' },
}

// Fictional preview identities and local seed fixtures share one source file.
// Preview data never enters the default application database.
export const demoAccounts = demoContent.accounts.map(({ name, username, bio, avatar }) => ({ name, username, bio, avatar }))
export const currentUser = demoAccounts[1]
const previewTimes = ['2 hours ago', '5 hours ago', 'Yesterday', 'Yesterday', '2 days ago', '3 days ago', '4 days ago', 'Last week']
const previewLikes = [128, 86, 214, 63, 171, 92, 147, 78]
export const demoPosts = demoContent.accounts.map((account, index) => ({
  id: `demo-post-${account.username}`,
  handle: account.username,
  name: account.name,
  avatar: account.avatar,
  image: account.image,
  alt: account.alt,
  location: account.location,
  caption: account.caption,
  likes: previewLikes[index],
  comments: account.comments.length,
  syntheticComments: account.comments,
  time: previewTimes[index],
  owned: account.username === currentUser.username,
}))
export const suggestedUsers = demoAccounts.filter(user => user.username !== currentUser.username).map((user, index) => ({
  handle: user.username,
  name: user.name,
  avatar: user.avatar,
  note: ['Fictional preview account', 'Fictional preview account', 'Fictional preview account'][index % 3],
}))
