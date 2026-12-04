# kotlinx.serialization: keep the generated serializers of the app's data classes.
-keepattributes *Annotation*, InnerClasses
-dontnote kotlinx.serialization.**
-keepclassmembers @kotlinx.serialization.Serializable class market.diyar.app.** {
    *** Companion;
    *** INSTANCE;
    kotlinx.serialization.KSerializer serializer(...);
}
-keep,includedescriptorclasses class market.diyar.app.**$$serializer { *; }
-keepclassmembers class market.diyar.app.** { *** Companion; }
