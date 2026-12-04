package market.diyar.app

import org.junit.Assert.assertEquals
import org.junit.Test

class SmsCodeTest {
    @Test fun webOtpLastLine() {
        assertEquals("123456", SmsCodeListener.extractCode("123456 is your Diyar.market code.\n- Diyar\n\ntaODZ9wzCA4\n@pm.wf1.com #123456"))
    }
    @Test fun loginCodeWithDash() {
        assertEquals("ABCD-EFGH", SmsCodeListener.extractCode("رمز الدخول: ABCD-EFGH\n\n@pm.wf1.com #ABCD-EFGH"))
    }
    @Test fun noLastLine() {
        assertEquals("482913", SmsCodeListener.extractCode("Your code is 482913. Do not share it."))
    }
}
