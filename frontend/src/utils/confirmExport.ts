import { ElMessageBox } from 'element-plus'

export async function confirmExport(title: string, message: string) {
  try {
    const { value } = await ElMessageBox.prompt(message + '请输入您的登录密码确认。', title, {
      inputType: 'password',
      inputPlaceholder: '超管本人登录密码',
      inputValidator: value => !!value || '请输入登录密码',
      confirmButtonText: '确认下载',
      cancelButtonText: '取消',
      closeOnClickModal: false,
    })
    return value
  } catch {
    return null
  }
}
