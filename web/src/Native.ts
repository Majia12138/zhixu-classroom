import {defineComponent,h} from 'vue'
// The shared H5 views need the browser's real FileList and checked state.
export const NativeField=defineComponent({
 inheritAttrs:false,
 props:['modelValue'],
 emits:['update:modelValue'],
 setup(props,{attrs,emit}){
 return ()=>h('input',{...attrs,
 checked:attrs.type==='radio'?props.modelValue===attrs.value:props.modelValue,
 onChange:(event:Event)=>{
 const el=event.target as HTMLInputElement
 if(attrs.type==='checkbox')emit('update:modelValue',el.checked)
 else if(attrs.type==='radio')emit('update:modelValue',attrs.value)
 else if(typeof attrs.onChange==='function')attrs.onChange(event)
 }})
 }
})
