let
    Source = Snowflake.Databases("YOUR_ORG-YOUR_ACCOUNT.snowflakecomputing.com", "ANALYTIQ_XS", [Implementation="2.0", Role="YOUR_AUTHORIZED_ROLE", CreateNavigationProperties=false]),
    Database = Source{[Name="ANALYTIQ_RETAIL_LAB", Kind="Database"]}[Data],
    Schema = Database{[Name="RUN_YOUR_RUN_ID", Kind="Schema"]}[Data],
    RetailView = Schema{[Name="BI_RETAIL", Kind="View"]}[Data],
    Imported = Table.TransformColumnNames(RetailView, Text.Lower),
    Typed = Table.TransformColumnTypes(Imported, {{"line_id", Int64.Type}, {"sale_date", type date}, {"invoice_no", type text}, {"product_code", type text}, {"product_label", type text}, {"country", type text}, {"customer_key", type text}, {"line_kind", type text}, {"quantity", Int64.Type}, {"amount_4dp", Int64.Type}, {"gross_4dp", Int64.Type}, {"cancel_4dp", Int64.Type}, {"net_4dp", Int64.Type}, {"duplicate_candidate", Int64.Type}}, "en-US"),
    Missing = Table.ReplaceValue(Typed, "", null, Replacer.ReplaceValue, {"customer_key"}),
    Keyed = Table.AddColumn(Missing, "product_key", each Binary.ToText(Text.ToBinary([product_code], TextEncoding.Utf8, false), BinaryEncoding.Hex), type text)
in
    Keyed
