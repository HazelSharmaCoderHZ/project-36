export default function Avatar({src,name,size=''}) { return <span className={'avatar '+size}><img src={src} alt=""/><span className="sr-only">{name}</span></span> }
